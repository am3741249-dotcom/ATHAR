from __future__ import annotations
import json, secrets
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config
from ..db import get_db
from ..models import User, Institution, UserSession, LoginAttempt, SSOProvider, UserPermission, AuditEvent, utcnow
from ..schemas import (
    RootRecoveryRequest, RefreshTokenRequest, ReauthRequest, PasswordChangeRequest,
    MfaResetRequest, WebAuthnRegisterComplete, SSOProviderCreate, SSOCallbackRequest,
    UserPermissionUpdate,
)
from ..security import (
    Principal, get_current_user, require_roles, require_authenticated,
    hash_password, verify_password, decrypt_secret, verify_totp,
    generate_recovery_codes, create_session_and_tokens, rotate_refresh_token,
    revoke_all_user_sessions, require_recent_reauth, issue_webauthn_challenge,
    verify_webauthn_challenge, effective_permissions,
)
from ..helpers import is_root, audit
from ..integrations.sso import verify_sso_assertion_signature, sanitize_sso_role, build_saml_sp_metadata

router = APIRouter(tags=['Authentication, Sessions, MFA & SSO'])

# ------------------------- Root Owner Secure Recovery -------------------------
@router.post('/api/v1/auth/root-recovery')
def recover_root_owner(payload: RootRecoveryRequest, db: Session = Depends(get_db)):
    if not config.ROOT_RECOVERY_TOKEN or len(config.ROOT_RECOVERY_TOKEN) < 20:
        raise HTTPException(503, 'Root recovery is disabled; configure ROOT_RECOVERY_TOKEN securely')
    if not secrets.compare_digest(payload.recovery_token, config.ROOT_RECOVERY_TOKEN):
        raise HTTPException(403, 'Invalid root recovery credential')
    root_user = db.scalar(select(User).where(User.role == 'ROOT_OWNER', User.username == payload.username))
    if not root_user:
        raise HTTPException(404, 'Exclusive Root Owner account not found')
    root_user.password_hash = hash_password(payload.new_password)
    root_user.password_changed_at = utcnow()
    root_user.failed_login_count = 0
    root_user.locked_until = None
    if payload.reset_mfa:
        root_user.mfa_enabled = False
        root_user.mfa_secret_enc = None
        root_user.mfa_last_counter = 0
        root_user.backup_codes_json = '[]'
    revoked = revoke_all_user_sessions(db, root_user, reason='root_owner_recovery')
    db.add(AuditEvent(
        institution_id=None, actor_id=root_user.id, action='ROOT_OWNER_RECOVERED',
        object_type='USER', object_id=str(root_user.id),
        details=f'Root recovery executed; reset_mfa={payload.reset_mfa}; revoked_sessions={revoked}',
    ))
    db.commit()
    return {
        'recovered': True,
        'revoked_sessions': revoked,
        'mfa_reset': payload.reset_mfa,
        'next_step': 'Sign in with the new password and immediately re-enroll MFA.',
    }

# ------------------------- Refresh, Logout, Sessions -------------------------
@router.post('/api/v1/auth/refresh')
def refresh_access_token(payload: RefreshTokenRequest, request: Request, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else ''
    ua = request.headers.get('user-agent', '')
    access, new_refresh, user = rotate_refresh_token(db, payload.refresh_token, ip_address=ip, user_agent=ua)
    return {
        'access_token': access,
        'refresh_token': new_refresh,
        'token_type': 'bearer',
        'expires_in': config.JWT_EXPIRE_MINUTES * 60,
        'mfa_enabled': user.mfa_enabled,
    }

@router.post('/api/v1/auth/logout')
def logout(user: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.jti:
        sess = db.scalar(select(UserSession).where(UserSession.token_jti == user.jti, UserSession.user_id == user.id))
        if sess:
            sess.revoked = True
            sess.revoked_reason = 'logout'
            db.commit()
    audit(db, user, 'USER_LOGOUT', 'USER', user.id)
    return {'logged_out': True}

@router.get('/api/v1/auth/sessions')
def list_my_sessions(user: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(UserSession).where(UserSession.user_id == user.id).order_by(UserSession.created_at.desc()).limit(50)
    ).all()
    return {
        'items': [{
            'id': s.id,
            'current': s.token_jti == user.jti,
            'ip_address': s.ip_address,
            'user_agent': s.user_agent,
            'mfa_verified': s.mfa_verified,
            'revoked': s.revoked,
            'revoked_reason': s.revoked_reason,
            'expires_at': s.expires_at.isoformat(),
            'created_at': s.created_at.isoformat(),
        } for s in rows]
    }

@router.post('/api/v1/auth/sessions/{session_id}/revoke')
def revoke_single_session(session_id: int, user: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    sess = db.get(UserSession, session_id)
    if not sess or (sess.user_id != user.id and not is_root(user)):
        raise HTTPException(404, 'Session not found')
    sess.revoked = True
    sess.revoked_reason = 'revoked_by_user' if sess.user_id == user.id else 'revoked_by_root'
    db.commit()
    audit(db, user, 'SESSION_REVOKED', 'USER', sess.user_id, f'session_id={sess.id}')
    return {'revoked': True, 'session_id': sess.id}

@router.post('/api/v1/auth/revoke-all')
def revoke_all_sessions_endpoint(user: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(User, user.id)
    count = revoke_all_user_sessions(db, row, reason='revoke_all_requested')
    audit(db, user, 'ALL_SESSIONS_REVOKED', 'USER', user.id, f'count={count}')
    return {'revoked_sessions': count}

# ------------------------- Reauthentication & Password Change -------------------------
@router.post('/api/v1/auth/reauthenticate')
def reauthenticate(payload: ReauthRequest, user: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(User, user.id)
    if not row or not verify_password(payload.password, row.password_hash):
        raise HTTPException(401, 'Reauthentication failed: invalid password')
    if row.mfa_enabled:
        if not payload.totp_code:
            raise HTTPException(401, 'Reauthentication requires a valid TOTP code')
        counter = verify_totp(decrypt_secret(row.mfa_secret_enc or ''), payload.totp_code, row.mfa_last_counter)
        if counter is None:
            raise HTTPException(401, 'Reauthentication failed: invalid or reused MFA code')
        row.mfa_last_counter = counter
    row.last_reauth_at = utcnow()
    db.commit()
    audit(db, user, 'PRIVILEGED_REAUTHENTICATED', 'USER', user.id)
    return {'reauthenticated': True, 'valid_for_seconds': config.REAUTH_WINDOW_SECONDS}

@router.post('/api/v1/auth/change-password')
def change_password(payload: PasswordChangeRequest, user: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(User, user.id)
    if not verify_password(payload.current_password, row.password_hash):
        raise HTTPException(401, 'Current password is incorrect')
    if payload.current_password == payload.new_password:
        raise HTTPException(422, 'New password must differ from current password')
    if row.mfa_enabled and payload.totp_code:
        counter = verify_totp(decrypt_secret(row.mfa_secret_enc or ''), payload.totp_code, row.mfa_last_counter)
        if counter is None:
            raise HTTPException(401, 'Invalid or reused MFA code')
        row.mfa_last_counter = counter
    row.password_hash = hash_password(payload.new_password)
    row.password_changed_at = utcnow()
    revoked = revoke_all_user_sessions(db, row, reason='password_changed')
    audit(db, user, 'PASSWORD_CHANGED', 'USER', user.id, f'revoked_sessions={revoked}')
    return {'password_changed': True, 'revoked_sessions': revoked, 'message': 'Password updated; sign in again.'}

# ------------------------- MFA Recovery Codes & Admin Reset -------------------------
@router.post('/api/v1/auth/mfa/recovery-codes')
def regenerate_recovery_codes(user: Principal = Depends(require_authenticated), db: Session = Depends(get_db)):
    row = db.get(User, user.id)
    if not row.mfa_enabled:
        raise HTTPException(400, 'Enable MFA before generating recovery codes')
    plain, hashed = generate_recovery_codes(10)
    row.backup_codes_json = json.dumps(hashed)
    db.commit()
    audit(db, user, 'MFA_RECOVERY_CODES_REGENERATED', 'USER', user.id)
    return {
        'recovery_codes': plain,
        'count': len(plain),
        'warning': 'Store these single-use recovery codes securely offline. They will not be shown again.',
    }

@router.post('/api/v1/admin/users/{user_id}/mfa/reset')
def admin_reset_user_mfa(
    user_id: int,
    payload: MfaResetRequest,
    db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR')),
):
    actor = db.get(User, user.id)
    require_recent_reauth(actor)
    target = db.get(User, user_id)
    if not target or (not is_root(user) and target.institution_id != user.institution_id):
        raise HTTPException(404, 'User not found')
    if target.role == 'ROOT_OWNER':
        raise HTTPException(403, 'Root Owner MFA cannot be reset via ordinary admin API; use root recovery procedure')
    if target.id == user.id:
        raise HTTPException(403, 'Separation of duties: cannot reset own MFA via admin reset endpoint')
    target.mfa_enabled = False
    target.mfa_secret_enc = None
    target.mfa_last_counter = 0
    target.backup_codes_json = '[]'
    revoked = revoke_all_user_sessions(db, target, reason='admin_mfa_reset')
    audit(db, user, 'USER_MFA_RESET', 'USER', target.id, f'reason={payload.reason}; revoked={revoked}')
    return {'user_id': target.id, 'mfa_enabled': False, 'revoked_sessions': revoked}

# ------------------------- WebAuthn / FIDO2 -------------------------
@router.post('/api/v1/auth/webauthn/register/begin')
def webauthn_register_begin(user: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(User, user.id)
    challenge = issue_webauthn_challenge(user.id)
    return {
        'challenge': challenge,
        'rp': {'id': config.WEBAUTHN_RP_ID, 'name': config.WEBAUTHN_RP_NAME},
        'user': {'id': str(row.id), 'name': row.username, 'displayName': row.username},
        'pubKeyCredParams': [{'type': 'public-key', 'alg': -7}, {'type': 'public-key', 'alg': -257}],
        'timeout': 300000,
        'attestation': 'none',
    }

@router.post('/api/v1/auth/webauthn/register/complete')
def webauthn_register_complete(
    payload: WebAuthnRegisterComplete,
    user: Principal = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_webauthn_challenge(user.id, payload.challenge):
        raise HTTPException(400, 'Invalid or expired WebAuthn challenge')
    row = db.get(User, user.id)
    creds = json.loads(row.webauthn_credentials_json or '[]')
    if any(c.get('credential_id') == payload.credential_id for c in creds):
        raise HTTPException(409, 'Credential ID already registered')
    creds.append({
        'credential_id': payload.credential_id,
        'public_key_b64': payload.public_key_b64,
        'label': payload.label,
        'registered_at': utcnow().isoformat(),
    })
    row.webauthn_credentials_json = json.dumps(creds)
    db.commit()
    audit(db, user, 'WEBAUTHN_CREDENTIAL_REGISTERED', 'USER', user.id, payload.label)
    return {'registered': True, 'credential_id': payload.credential_id, 'total_credentials': len(creds)}

@router.get('/api/v1/auth/webauthn/credentials')
def list_webauthn_credentials(user: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(User, user.id)
    creds = json.loads(row.webauthn_credentials_json or '[]')
    return {
        'items': [
            {'credential_id': c['credential_id'], 'label': c.get('label', ''), 'registered_at': c.get('registered_at', '')}
            for c in creds
        ]
    }

@router.delete('/api/v1/auth/webauthn/credentials/{credential_id}')
def delete_webauthn_credential(credential_id: str, user: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(User, user.id)
    creds = json.loads(row.webauthn_credentials_json or '[]')
    new_creds = [c for c in creds if c.get('credential_id') != credential_id]
    if len(new_creds) == len(creds):
        raise HTTPException(404, 'Credential not found')
    row.webauthn_credentials_json = json.dumps(new_creds)
    db.commit()
    audit(db, user, 'WEBAUTHN_CREDENTIAL_REMOVED', 'USER', user.id, credential_id[:80])
    return {'deleted': True}

# ------------------------- Security Monitoring -------------------------
@router.get('/api/v1/auth/security-events')
def security_events(
    limit: int = 50,
    db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'AUDITOR')),
):
    limit = max(1, min(limit, 200))
    attempts = db.scalars(select(LoginAttempt).order_by(LoginAttempt.created_at.desc()).limit(limit)).all()
    if not is_root(user):
        inst_usernames = set(db.scalars(select(User.username).where(User.institution_id == user.institution_id)).all())
        attempts = [a for a in attempts if a.username in inst_usernames]
    locked_q = select(User).where(User.locked_until.is_not(None))
    if not is_root(user):
        locked_q = locked_q.where(User.institution_id == user.institution_id)
    locked_users = db.scalars(locked_q).all()
    return {
        'login_attempts': [{
            'id': a.id, 'username': a.username, 'ip_address': a.ip_address,
            'success': a.success, 'failure_reason': a.failure_reason,
            'created_at': a.created_at.isoformat(),
        } for a in attempts],
        'locked_accounts': [{
            'id': u.id, 'username': u.username, 'role': u.role,
            'locked_until': u.locked_until.isoformat() if u.locked_until else None,
        } for u in locked_users],
    }

# ------------------------- Granular Permissions -------------------------
@router.get('/api/v1/admin/users/{user_id}/permissions')
def get_user_permissions(
    user_id: int,
    db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR')),
):
    target = db.get(User, user_id)
    if not target or (not is_root(user) and target.institution_id != user.institution_id):
        raise HTTPException(404, 'User not found')
    return {
        'user_id': target.id,
        'role': target.role,
        'effective_permissions': sorted(effective_permissions(db, target)),
    }

@router.post('/api/v1/admin/users/{user_id}/permissions')
def set_user_permission(
    user_id: int,
    payload: UserPermissionUpdate,
    db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR')),
):
    target = db.get(User, user_id)
    if not target or (not is_root(user) and target.institution_id != user.institution_id):
        raise HTTPException(404, 'User not found')
    if target.role == 'ROOT_OWNER':
        raise HTTPException(403, 'Root Owner permissions are immutable')
    if target.id == user.id:
        raise HTTPException(403, 'Self-permission modification is prohibited')
    if not is_root(user) and payload.permission in {'institutions:manage', 'users:manage_all', 'system:configure', 'sso:configure'}:
        raise HTTPException(403, 'Only Root Owner can grant cross-tenant or system-level permissions')
    existing = db.scalar(select(UserPermission).where(UserPermission.user_id == target.id, UserPermission.permission == payload.permission))
    if existing:
        existing.granted = payload.granted
        existing.granted_by_id = user.id
    else:
        db.add(UserPermission(
            institution_id=target.institution_id,
            user_id=target.id,
            permission=payload.permission,
            granted=payload.granted,
            granted_by_id=user.id,
        ))
    db.commit()
    audit(db, user, 'USER_PERMISSION_UPDATED', 'USER', target.id, f'{payload.permission}={payload.granted}')
    return {'user_id': target.id, 'permission': payload.permission, 'granted': payload.granted}

# ------------------------- Configurable OIDC & SAML SSO -------------------------
@router.get('/api/v1/auth/sso/providers')
def list_sso_providers(db: Session = Depends(get_db)):
    rows = db.scalars(select(SSOProvider).where(SSOProvider.enabled.is_(True)).order_by(SSOProvider.name)).all()
    return {
        'oidc_env_enabled': config.OIDC_ENABLED,
        'saml_env_enabled': config.SAML_ENABLED,
        'providers': [{
            'id': p.id, 'name': p.name, 'protocol': p.protocol,
            'issuer_url': p.issuer_url, 'enabled': p.enabled,
        } for p in rows],
    }

@router.post('/api/v1/admin/sso/providers')
def configure_sso_provider(
    payload: SSOProviderCreate,
    db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER')),
):
    if payload.default_institution_id:
        inst = db.get(Institution, payload.default_institution_id)
        if not inst or not inst.active:
            raise HTTPException(404, 'Active default institution not found')
    existing = db.scalar(select(SSOProvider).where(SSOProvider.name == payload.name))
    if existing:
        existing.protocol = payload.protocol
        existing.issuer_url = payload.issuer_url
        existing.client_id = payload.client_id
        existing.metadata_url = payload.metadata_url
        existing.default_institution_id = payload.default_institution_id
        existing.default_role = payload.default_role
        existing.enabled = payload.enabled
        row = existing
    else:
        row = SSOProvider(
            name=payload.name, protocol=payload.protocol, issuer_url=payload.issuer_url,
            client_id=payload.client_id, metadata_url=payload.metadata_url,
            default_institution_id=payload.default_institution_id, default_role=payload.default_role,
            enabled=payload.enabled, created_by_id=user.id,
        )
        db.add(row)
    db.commit()
    db.refresh(row)
    audit(db, user, 'SSO_PROVIDER_CONFIGURED', 'SSO_PROVIDER', row.id, f'{row.name}:{row.protocol}:enabled={row.enabled}')
    return {'id': row.id, 'name': row.name, 'protocol': row.protocol, 'enabled': row.enabled}

@router.get('/api/v1/auth/sso/saml/metadata')
def saml_sp_metadata():
    return Response(build_saml_sp_metadata(), media_type='application/xml')

@router.post('/api/v1/auth/sso/callback')
def sso_callback(payload: SSOCallbackRequest, request: Request, db: Session = Depends(get_db)):
    provider = db.scalar(select(SSOProvider).where(SSOProvider.name == payload.provider_name, SSOProvider.enabled.is_(True)))
    if not provider:
        raise HTTPException(404, 'Enabled SSO provider not found')
    if not verify_sso_assertion_signature(provider.name, payload.subject, payload.username, payload.assertion_signature):
        raise HTTPException(401, 'Invalid SSO assertion signature or SSO signing secret not configured')
    try:
        resolved_role = sanitize_sso_role(payload.claimed_role, provider.default_role)
    except PermissionError as exc:
        raise HTTPException(403, str(exc))

    user = db.scalar(select(User).where(User.username == payload.username))
    if user:
        if user.role == 'ROOT_OWNER':
            raise HTTPException(403, 'External identity providers cannot authenticate or modify ROOT_OWNER')
        if not user.active:
            raise HTTPException(401, 'Inactive account')
    else:
        if not provider.default_institution_id:
            raise HTTPException(403, 'SSO provider lacks a configured default institution for JIT provisioning')
        user = User(
            institution_id=provider.default_institution_id,
            username=payload.username,
            password_hash=hash_password(secrets.token_urlsafe(32)),
            role=resolved_role,
            active=True,
            sso_provider=provider.name,
            sso_subject=payload.subject,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

    ip = request.client.host if request.client else ''
    ua = request.headers.get('user-agent', '')
    user.last_login_at = utcnow()
    access, refresh, _ = create_session_and_tokens(db, user, mfa_verified=user.mfa_enabled, ip_address=ip, user_agent=ua)
    db.add(AuditEvent(
        institution_id=user.institution_id, actor_id=user.id, action='SSO_LOGIN_SUCCESS',
        object_type='USER', object_id=str(user.id), details=f'provider={provider.name}',
    ))
    db.commit()
    return {
        'access_token': access,
        'refresh_token': refresh,
        'token_type': 'bearer',
        'expires_in': config.JWT_EXPIRE_MINUTES * 60,
        'role': user.role,
        'mfa_setup_required': user.role in config.PRIVILEGED_ROLES and not user.mfa_enabled,
    }
