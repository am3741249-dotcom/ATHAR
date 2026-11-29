from __future__ import annotations
import base64, hashlib, hmac, json, os, secrets, time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt
from jwt import InvalidTokenError
from sqlalchemy import select
from sqlalchemy.orm import Session
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from . import config
from .config import (
    JWT_ISSUER, JWT_EXPIRE_MINUTES, REFRESH_TOKEN_EXPIRE_MINUTES,
    REAUTH_WINDOW_SECONDS, ALL_ROLES, PRIVILEGED_ROLES, ROLE_PERMISSIONS,
)
from .db import get_db
from .models import User, Institution, UserSession, RefreshToken, UserPermission, utcnow

bearer = HTTPBearer(auto_error=False)
PASSWORD_N = 2**14
PASSWORD_R = 8
PASSWORD_P = 1
MAX_FAILED_LOGINS = 7
LOCK_MINUTES = 15

# In-memory short-lived WebAuthn challenges: user_id -> (challenge, expires_ts)
_WEBAUTHN_CHALLENGES: dict[int, tuple[str, float]] = {}

@dataclass
class Principal:
    id: int
    institution_id: int | None
    role: str
    mfa: bool
    jti: str | None = None

def hash_password(password: str) -> str:
    if len(password) < 12:
        raise ValueError('Password must be at least 12 characters')
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=PASSWORD_N, r=PASSWORD_R, p=PASSWORD_P, dklen=64)
    return f'scrypt${PASSWORD_N}${PASSWORD_R}${PASSWORD_P}${base64.urlsafe_b64encode(salt).decode()}${base64.urlsafe_b64encode(digest).decode()}'

def verify_password(password: str, encoded: str) -> bool:
    try:
        scheme, n, r, p, salt_b64, digest_b64 = encoded.split('$', 5)
        if scheme != 'scrypt':
            return False
        salt = base64.urlsafe_b64decode(salt_b64.encode())
        expected = base64.urlsafe_b64decode(digest_b64.encode())
        actual = hashlib.scrypt(password.encode(), salt=salt, n=int(n), r=int(r), p=int(p), dklen=len(expected))
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False

def _mfa_key() -> bytes:
    if not config.MFA_ENCRYPTION_KEY:
        raise RuntimeError('MFA_ENCRYPTION_KEY must be configured before MFA enrollment')
    return hashlib.sha256(config.MFA_ENCRYPTION_KEY.encode()).digest()

def encrypt_secret(secret: str) -> str:
    nonce = os.urandom(12)
    ciphertext = AESGCM(_mfa_key()).encrypt(nonce, secret.encode(), b'cdp:mfa:v1')
    return base64.urlsafe_b64encode(nonce + ciphertext).decode()

def decrypt_secret(encoded: str) -> str:
    raw = base64.urlsafe_b64decode(encoded.encode())
    return AESGCM(_mfa_key()).decrypt(raw[:12], raw[12:], b'cdp:mfa:v1').decode()

def generate_totp_secret() -> str:
    return base64.b32encode(os.urandom(20)).decode().rstrip('=')

def totp_counter(secret: str, counter: int) -> str:
    key = base64.b32decode(secret + '=' * ((8 - len(secret) % 8) % 8))
    msg = counter.to_bytes(8, 'big')
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    number = (int.from_bytes(digest[offset:offset + 4], 'big') & 0x7fffffff) % 1_000_000
    return f'{number:06d}'

def verify_totp(secret: str, code: str, last_counter: int = 0) -> int | None:
    now_counter = int(time.time() // 30)
    for counter in (now_counter - 1, now_counter, now_counter + 1):
        if counter > last_counter and hmac.compare_digest(totp_counter(secret, counter), str(code).zfill(6)):
            return counter
    return None

def generate_recovery_codes(count: int = 10) -> tuple[list[str], list[str]]:
    """Return (plaintext_codes_for_one_time_display, salted_hashed_records_for_db)."""
    plain: list[str] = []
    hashed: list[str] = []
    for _ in range(count):
        raw = secrets.token_hex(4).upper()
        code = f'{raw[:4]}-{raw[4:]}'
        salt = secrets.token_hex(8)
        digest = hashlib.sha256(f'{salt}:{code}'.encode('utf-8')).hexdigest()
        plain.append(code)
        hashed.append(f'{salt}${digest}')
    return plain, hashed

def consume_recovery_code(user: User, code: str) -> bool:
    normalized = (code or '').strip().upper()
    if not normalized:
        return False
    try:
        stored = json.loads(user.backup_codes_json or '[]')
    except json.JSONDecodeError:
        return False
    if not isinstance(stored, list):
        return False
    matched_idx = None
    for idx, entry in enumerate(stored):
        if not isinstance(entry, str) or '$' not in entry:
            continue
        salt, expected = entry.split('$', 1)
        actual = hashlib.sha256(f'{salt}:{normalized}'.encode('utf-8')).hexdigest()
        if hmac.compare_digest(actual, expected):
            matched_idx = idx
            break
    if matched_idx is None:
        return False
    stored.pop(matched_idx)
    user.backup_codes_json = json.dumps(stored)
    return True

def generate_jti() -> str:
    return secrets.token_hex(16)

def hash_opaque_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode('utf-8')).hexdigest()

def issue_token(user: User, mfa: bool, jti: str | None = None) -> str:
    now = datetime.now(timezone.utc)
    token_jti = jti or generate_jti()
    payload = {
        'sub': str(user.id),
        'role': user.role,
        'institution_id': user.institution_id,
        'mfa': mfa,
        'jti': token_jti,
        'ver': user.session_version or 0,
        'iss': JWT_ISSUER,
        'iat': now,
        'exp': now + timedelta(minutes=JWT_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, config.JWT_SECRET, algorithm='HS256')

def create_session_and_tokens(
    db: Session,
    user: User,
    mfa_verified: bool,
    ip_address: str = '',
    user_agent: str = '',
) -> tuple[str, str, UserSession]:
    now = utcnow()
    jti = generate_jti()
    session = UserSession(
        user_id=user.id,
        token_jti=jti,
        ip_address=ip_address[:64],
        user_agent=user_agent[:500],
        mfa_verified=mfa_verified,
        revoked=False,
        expires_at=now + timedelta(minutes=JWT_EXPIRE_MINUTES),
        last_seen_at=now,
    )
    db.add(session)
    db.flush()

    raw_refresh = secrets.token_urlsafe(48)
    family_id = secrets.token_hex(16)
    rt = RefreshToken(
        user_id=user.id,
        session_id=session.id,
        family_id=family_id,
        token_hash=hash_opaque_token(raw_refresh),
        revoked=False,
        expires_at=now + timedelta(minutes=REFRESH_TOKEN_EXPIRE_MINUTES),
    )
    db.add(rt)
    db.commit()
    db.refresh(session)
    access_token = issue_token(user, mfa_verified, jti=jti)
    return access_token, raw_refresh, session

def rotate_refresh_token(
    db: Session,
    raw_refresh_token: str,
    ip_address: str = '',
    user_agent: str = '',
) -> tuple[str, str, User]:
    token_hash = hash_opaque_token(raw_refresh_token)
    rt = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    if not rt:
        raise HTTPException(401, 'Invalid refresh token')
    now = utcnow()
    exp = rt.expires_at if rt.expires_at.tzinfo else rt.expires_at.replace(tzinfo=timezone.utc)
    if rt.revoked:
        # Refresh token reuse detected -> revoke entire token family & all sessions for safety
        family_tokens = db.scalars(select(RefreshToken).where(RefreshToken.family_id == rt.family_id)).all()
        for ft in family_tokens:
            ft.revoked = True
        sessions = db.scalars(select(UserSession).where(UserSession.user_id == rt.user_id, UserSession.revoked.is_(False))).all()
        for sess in sessions:
            sess.revoked = True
            sess.revoked_reason = 'refresh_token_reuse_detected'
        db.commit()
        raise HTTPException(401, 'Refresh token reuse detected; session family revoked')
    if exp <= now:
        rt.revoked = True
        db.commit()
        raise HTTPException(401, 'Refresh token expired')
    user = db.get(User, rt.user_id)
    if not user or not user.active:
        raise HTTPException(401, 'Inactive or unknown account')
    if user.institution_id is not None:
        inst = db.get(Institution, user.institution_id)
        if not inst or not inst.active:
            raise HTTPException(403, 'Institution is inactive')

    prev_session = db.get(UserSession, rt.session_id) if rt.session_id else None
    mfa_verified = bool(prev_session.mfa_verified) if prev_session else bool(user.mfa_enabled)
    if prev_session:
        prev_session.revoked = True
        prev_session.revoked_reason = 'rotated'

    jti = generate_jti()
    new_session = UserSession(
        user_id=user.id,
        token_jti=jti,
        ip_address=ip_address[:64],
        user_agent=user_agent[:500],
        mfa_verified=mfa_verified,
        revoked=False,
        expires_at=now + timedelta(minutes=JWT_EXPIRE_MINUTES),
        last_seen_at=now,
    )
    db.add(new_session)
    db.flush()

    new_raw = secrets.token_urlsafe(48)
    new_rt = RefreshToken(
        user_id=user.id,
        session_id=new_session.id,
        family_id=rt.family_id,
        token_hash=hash_opaque_token(new_raw),
        revoked=False,
        expires_at=now + timedelta(minutes=REFRESH_TOKEN_EXPIRE_MINUTES),
    )
    db.add(new_rt)
    db.flush()
    rt.revoked = True
    rt.replaced_by_id = new_rt.id
    db.commit()
    return issue_token(user, mfa_verified, jti=jti), new_raw, user

def revoke_all_user_sessions(db: Session, user: User, reason: str = 'revoked_by_user') -> int:
    user.session_version = (user.session_version or 0) + 1
    sessions = db.scalars(select(UserSession).where(UserSession.user_id == user.id, UserSession.revoked.is_(False))).all()
    for s in sessions:
        s.revoked = True
        s.revoked_reason = reason[:200]
    tokens = db.scalars(select(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked.is_(False))).all()
    for t in tokens:
        t.revoked = True
    db.commit()
    return len(sessions)

def check_recent_reauth(user_row: User) -> bool:
    if not user_row.last_reauth_at:
        return False
    ts = user_row.last_reauth_at
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return (utcnow() - ts).total_seconds() <= REAUTH_WINDOW_SECONDS

def require_recent_reauth(user_row: User):
    if not check_recent_reauth(user_row):
        raise HTTPException(428, 'Privileged action requires recent reauthentication (/api/v1/auth/reauthenticate)')

def issue_webauthn_challenge(user_id: int) -> str:
    challenge = base64.urlsafe_b64encode(os.urandom(32)).decode().rstrip('=')
    _WEBAUTHN_CHALLENGES[user_id] = (challenge, time.time() + 300)
    return challenge

def verify_webauthn_challenge(user_id: int, challenge: str) -> bool:
    entry = _WEBAUTHN_CHALLENGES.pop(user_id, None)
    if not entry:
        return False
    expected, exp_ts = entry
    return time.time() <= exp_ts and hmac.compare_digest(expected, challenge)

def effective_permissions(db: Session, user: User) -> set[str]:
    perms = set(ROLE_PERMISSIONS.get(user.role, []))
    overrides = db.scalars(select(UserPermission).where(UserPermission.user_id == user.id)).all()
    for ov in overrides:
        if ov.granted:
            perms.add(ov.permission)
        else:
            perms.discard(ov.permission)
    return perms

def get_current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> Principal:
    if not creds:
        raise HTTPException(401, 'Authentication required')
    try:
        payload = jwt.decode(creds.credentials, config.JWT_SECRET, algorithms=['HS256'], issuer=JWT_ISSUER)
        user_id = int(payload['sub'])
    except (InvalidTokenError, KeyError, ValueError, TypeError):
        raise HTTPException(401, 'Invalid or expired token')
    user = db.get(User, user_id)
    if not user or not user.active:
        raise HTTPException(401, 'Inactive or unknown account')
    if user.institution_id is not None:
        institution = db.get(Institution, user.institution_id)
        if not institution or not institution.active:
            raise HTTPException(403, 'Institution is inactive')
    if payload.get('role') != user.role or payload.get('institution_id') != user.institution_id:
        raise HTTPException(401, 'Session permissions changed; sign in again')
    if payload.get('ver', 0) != (user.session_version or 0):
        raise HTTPException(401, 'Session has been revoked; sign in again')
    jti = payload.get('jti')
    if jti:
        sess = db.scalar(select(UserSession).where(UserSession.token_jti == jti))
        if sess is not None and sess.revoked:
            raise HTTPException(401, 'Session has been revoked; sign in again')
    return Principal(user.id, user.institution_id, user.role, bool(payload.get('mfa')), jti=jti)

def require_roles(*roles: str):
    def dependency(user: Principal = Depends(get_current_user)):
        allowed = set(roles)
        if user.role not in allowed:
            raise HTTPException(403, 'Insufficient permissions')
        if user.role in PRIVILEGED_ROLES and not user.mfa:
            raise HTTPException(403, 'MFA enrollment and verification required for privileged actions')
        return user
    return dependency

def require_authenticated(user: Principal = Depends(get_current_user)):
    if user.role in PRIVILEGED_ROLES and not user.mfa:
        raise HTTPException(403, 'MFA enrollment and verification required')
    return user

def validate_role(role: str):
    if role not in ALL_ROLES:
        raise HTTPException(422, 'Unknown role')
