from __future__ import annotations
import hashlib, html, json, os, secrets
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import quote
from io import BytesIO

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, Response, PlainTextResponse
from sqlalchemy.orm import Session
from sqlalchemy import select, func, and_, or_
from sqlalchemy.exc import IntegrityError
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from . import config
from .db import Base, engine, get_db
from .models import (
    Institution, User, Case, CaseLink, CaseNote, SocialAccount, OfficialAccount,
    PublicContent, Evidence, CustodyEvent, CustodyCheckpoint, AnalysisFinding,
    IntelligenceCorrelation, PlatformReport, LegalRequest, Escalation, AuditEvent,
    LoginAttempt, utcnow,
)
from .schemas import (
    BootstrapRoot, LoginRequest, InstitutionCreate, InstitutionUpdate,
    UserCreate, UserRoleUpdate, CaseCreate, CaseStatusUpdate,
    AssignmentUpdate, CaseTransferRequest, CaseLinkCreate, AccountCreate,
    PublicContentCreate, AnalysisCreate, AnalysisReview, ReportCreate,
    PlatformReportUpdate, LegalRequestCreate, LegalRequestDecision,
    EscalationCreate, EscalationUpdate, OfficialAccountCreate,
    CustodyEventCreate, LegalRequestStatusUpdate, ClosureRequest,
    CaseNoteCreate, ReportVerifyPayload,
)
from .security import (
    Principal, get_current_user, require_roles, require_authenticated,
    hash_password, verify_password, encrypt_secret, decrypt_secret,
    generate_totp_secret, verify_totp, generate_recovery_codes,
    consume_recovery_code, create_session_and_tokens, effective_permissions,
)
from .config import (
    MAX_UPLOAD_BYTES, ALLOWED_MIME_TYPES, MAX_REPORT_ROWS, AUTO_CREATE_DB,
    PRIVILEGED_ROLES, CORS_ORIGINS, ROLE_PERMISSIONS,
)
from .services import (
    sha256_bytes, canonical_json_bytes, save_evidence_with_descriptor,
    verify_file, read_evidence, validate_file_signature, classify_content,
    run_synthetic_benchmark, scan_evidence_bytes, write_external_checkpoint,
    ANALYSIS_VERSION,
)
from .helpers import (
    is_root, tenant_filter, audit, ensure_case_member, get_case,
    visible_cases_query, append_custody_event, custody_verification,
    get_evidence, parse_iso,
)
from .integrations.platforms import get_platform_adapter
from .middleware import SecurityAndObservabilityMiddleware, METRICS
from .routers import auth_ext, correlation, system

if AUTO_CREATE_DB:
    Base.metadata.create_all(bind=engine)

app = FastAPI(
    title='Cyber Defense Platform — SMTII',
    version='1.0.0-rc1',
    description='Evidence-driven, human-reviewed social media threat intelligence & investigation platform',
)
app.add_middleware(SecurityAndObservabilityMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=['GET', 'POST', 'PATCH', 'DELETE', 'OPTIONS'],
    allow_headers=['Authorization', 'Content-Type', 'X-Request-ID'],
)

app.include_router(auth_ext.router)
app.include_router(correlation.router)
app.include_router(system.router)

# ------------------------- report payload builder -------------------------
def report_payload(db: Session, case: Case) -> dict:
    notes = db.scalars(select(CaseNote).where(CaseNote.case_id == case.id).order_by(CaseNote.created_at.asc())).all()
    accounts = db.scalars(select(SocialAccount).where(SocialAccount.case_id == case.id)).all()
    content = db.scalars(select(PublicContent).where(PublicContent.case_id == case.id)).all()
    evidences = db.scalars(select(Evidence).where(Evidence.case_id == case.id)).all()
    findings = db.scalars(select(AnalysisFinding).where(AnalysisFinding.case_id == case.id)).all()
    reports = db.scalars(select(PlatformReport).where(PlatformReport.case_id == case.id)).all()
    legal = db.scalars(select(LegalRequest).where(LegalRequest.case_id == case.id)).all()
    escalations = db.scalars(select(Escalation).where(Escalation.case_id == case.id)).all()
    correlations = db.scalars(
        select(IntelligenceCorrelation).where(
            (IntelligenceCorrelation.source_case_id == case.id) | (IntelligenceCorrelation.target_case_id == case.id)
        )
    ).all()

    related_audit_objects = [
        ('CASE', [case.id]), ('CASE_NOTE', [x.id for x in notes]),
        ('ACCOUNT', [x.id for x in accounts]), ('PUBLIC_CONTENT', [x.id for x in content]),
        ('EVIDENCE', [x.id for x in evidences]), ('ANALYSIS_FINDING', [x.id for x in findings]),
        ('CORRELATION', [x.id for x in correlations]), ('PLATFORM_REPORT', [x.id for x in reports]),
        ('LEGAL_REQUEST', [x.id for x in legal]), ('ESCALATION', [x.id for x in escalations]),
    ]
    audit_scope = or_(*[
        and_(AuditEvent.object_type == object_type, AuditEvent.object_id.in_([str(value) for value in ids]))
        for object_type, ids in related_audit_objects if ids
    ])
    audit_rows = db.scalars(
        select(AuditEvent)
        .where(
            AuditEvent.institution_id == case.institution_id,
            audit_scope,
            AuditEvent.action.notin_(['CASE_REPORT_EXPORTED', 'CASE_REPORT_INTEGRITY_VERIFIED']),
        )
        .order_by(AuditEvent.created_at.asc())
        .limit(MAX_REPORT_ROWS)
    ).all()

    custody = {}
    custody_histories = {}
    for evidence in evidences:
        custody[str(evidence.id)] = custody_verification(db, evidence)
        ev_events = db.scalars(
            select(CustodyEvent).where(CustodyEvent.evidence_id == evidence.id).order_by(CustodyEvent.sequence_no.asc())
        ).all()
        custody_histories[str(evidence.id)] = [
            {'sequence': e.sequence_no, 'event_type': e.event_type, 'actor_id': e.actor_id,
             'event_hash': e.event_hash, 'created_at': e.created_at.isoformat()}
            for e in ev_events
        ]

    inst = db.get(Institution, case.institution_id)
    unverified_findings = [
        {'id': x.id, 'classification': x.classification, 'confidence': x.confidence, 'reviewer_status': x.reviewer_status}
        for x in findings if x.reviewer_status == 'PENDING'
    ]
    timeline_items = _build_case_timeline_items(db, case)

    payload = {
        'report_metadata': {
            'generated_at': utcnow().isoformat(),
            'format_version': '1.1',
            'environment': 'deployment-configured',
            'institution_id': case.institution_id,
            'report_integrity_method': 'SHA-256 over canonical UTF-8 JSON; report_integrity_hash and generated_at excluded from hash input',
        },
        'institution': {'id': inst.id, 'code': inst.code, 'name': inst.name} if inst else None,
        'case': {
            'id': case.id, 'reference': case.reference, 'title': case.title, 'description': case.description,
            'category': case.category, 'severity': case.severity, 'priority': case.priority,
            'status': case.status, 'assigned_to_id': case.assigned_to_id,
            'supervisor_id': case.supervisor_id, 'legal_reviewer_id': case.legal_reviewer_id,
            'closure_reason': case.closure_reason,
            'created_at': case.created_at.isoformat(), 'updated_at': case.updated_at.isoformat(),
        },
        'incident_summary': {
            'title': case.title,
            'category': case.category,
            'severity': case.severity,
            'status': case.status,
            'accounts_count': len(accounts),
            'public_content_count': len(content),
            'evidence_count': len(evidences),
            'findings_count': len(findings),
            'unverified_findings_count': len(unverified_findings),
            'platform_reports_count': len(reports),
            'legal_requests_count': len(legal),
        },
        'investigation_notes': [
            {'id': x.id, 'author_id': x.author_id, 'body': x.body, 'visibility': x.visibility, 'created_at': x.created_at.isoformat()}
            for x in notes
        ],
        'accounts': [
            {'id': x.id, 'platform': x.platform, 'profile_url': x.profile_url, 'public_id': x.public_id,
             'username': x.username, 'display_name': x.display_name, 'verification_status': x.verification_status,
             'impersonation_assessment': x.impersonation_assessment}
            for x in accounts
        ],
        'public_content': [
            {'id': x.id, 'platform': x.platform, 'content_type': x.content_type, 'content_url': x.content_url,
             'text_excerpt': x.text_excerpt, 'source_status': x.source_status,
             'collection_method': x.collection_method, 'collection_source': x.collection_source,
             'collection_limitations': x.collection_limitations, 'collected_at': x.collected_at.isoformat()}
            for x in content
        ],
        'evidence': [
            {'id': x.id, 'filename': x.original_filename, 'mime_type': x.mime_type,
             'size_bytes': x.size_bytes, 'sha256': x.sha256, 'collection_method': x.collection_method,
             'storage_backend': x.storage_backend, 'worm_immutable': bool(x.worm_immutable),
             'malware_scan_status': x.malware_scan_status, 'legal_hold': bool(x.legal_hold),
             'sealed': bool(x.sealed), 'custody_verification': custody[str(x.id)],
             'custody_history': custody_histories[str(x.id)]}
            for x in evidences
        ],
        'analysis_findings': [
            {'id': x.id, 'classification': x.classification, 'original_classification': x.original_classification,
             'confidence': x.confidence, 'evidence_ids': json.loads(x.evidence_ids_json or '[]'),
             'contextual_factors': json.loads(x.contextual_factors_json or '[]'),
             'language_detected': x.language_detected, 'excerpt': x.excerpt,
             'explanation': x.explanation, 'limitations': x.limitations,
             'reviewer_status': x.reviewer_status, 'reviewer_notes': x.reviewer_notes,
             'rule_version': x.rule_version, 'created_at': x.created_at.isoformat()}
            for x in findings
        ],
        'unverified_findings': unverified_findings,
        'correlations': [
            {'id': c.id, 'source_case_id': c.source_case_id, 'target_case_id': c.target_case_id,
             'correlation_type': c.correlation_type, 'confidence': c.confidence,
             'reason': c.reason, 'reviewer_status': c.reviewer_status, 'identity_conclusion': False}
            for c in correlations
        ],
        'platform_reports': [
            {'id': x.id, 'platform': x.platform, 'category': x.report_category, 'status': x.status,
             'official_reference': x.official_reference, 'response_notes': x.response_notes,
             'outcome_verified': x.outcome_verified, 'response_evidence_id': x.response_evidence_id}
            for x in reports
        ],
        'legal_request_references': [
            {'id': x.id, 'type': x.request_type, 'reference': x.reference_number,
             'court_order_reference': x.court_order_reference, 'international_coop_ref': x.international_coop_ref,
             'status': x.status, 'destination': x.destination, 'legal_basis': x.legal_basis,
             'response_classification': x.response_classification, 'response_notes': x.response_notes,
             'response_evidence_id': x.response_evidence_id,
             'retention_deadline': x.retention_deadline.isoformat() if x.retention_deadline else None}
            for x in legal
        ],
        'escalations': [
            {'id': x.id, 'destination': x.destination, 'reason': x.reason, 'status': x.status,
             'reference_number': x.reference_number,
             'next_followup_at': x.next_followup_at.isoformat() if x.next_followup_at else None}
            for x in escalations
        ],
        'investigation_timeline': timeline_items,
        'audit_events': [
            {'id': x.id, 'actor_id': x.actor_id, 'action': x.action, 'object_type': x.object_type,
             'object_id': x.object_id, 'created_at': x.created_at.isoformat()}
            for x in audit_rows
        ],
        'limitations': [
            'Rule-based classifications are triage indicators, not proof or legal findings.',
            'User-submitted screenshots/URLs are not independently authenticated unless separately verified.',
            'A report or evidence SHA-256 hash verifies byte integrity against a recorded digest; it alone does not establish legal authenticity or source truth.',
            'Identity attribution requires independent evidence and lawful authority.',
            'Correlations indicate repeated public indicators only and never prove real-world identity.',
        ],
        'final_assessment': 'Not automatically assigned. Authorized human reviewer must document the case disposition.',
    }
    hash_input = json.loads(json.dumps(payload, default=str))
    hash_input['report_metadata'].pop('generated_at', None)
    integrity = hashlib.sha256(canonical_json_bytes(hash_input)).hexdigest()
    payload['report_integrity_hash'] = integrity
    return payload

def _build_case_timeline_items(db: Session, case: Case) -> list[dict]:
    case_id = case.id
    timeline = [{
        'event_type': 'CASE_CREATED', 'timestamp': case.created_at.isoformat(),
        'actor_id': case.created_by_id, 'description': f'Case {case.reference} created',
    }]
    for note in db.scalars(select(CaseNote).where(CaseNote.case_id == case_id)).all():
        timeline.append({'event_type': 'INTERNAL_NOTE_ADDED', 'timestamp': note.created_at.isoformat(),
                         'actor_id': note.author_id, 'description': 'Internal investigation note recorded'})
    for ev in db.scalars(select(Evidence).where(Evidence.case_id == case_id)).all():
        timeline.append({'event_type': 'EVIDENCE_REGISTERED', 'timestamp': ev.created_at.isoformat(),
                         'actor_id': ev.collected_by_id, 'description': f'Evidence #{ev.id} hash {ev.sha256}'})
        for event in db.scalars(select(CustodyEvent).where(CustodyEvent.evidence_id == ev.id)).all():
            timeline.append({'event_type': f'CUSTODY_{event.event_type}', 'timestamp': event.created_at.isoformat(),
                             'actor_id': event.actor_id, 'description': event.description, 'evidence_id': ev.id})
    for model, label, actor_field, description_fn in [
        (AnalysisFinding, 'ANALYSIS', 'reviewed_by_id', lambda x: f'{x.classification} ({x.reviewer_status})'),
        (PlatformReport, 'PLATFORM_REPORT', 'created_by_id', lambda x: f'{x.platform}: {x.status}'),
        (LegalRequest, 'LEGAL_REQUEST', 'created_by_id', lambda x: f'{x.request_type}: {x.status}'),
        (Escalation, 'ESCALATION', 'created_by_id', lambda x: f'{x.destination}: {x.status}'),
    ]:
        for row in db.scalars(select(model).where(model.case_id == case_id)).all():
            timestamp = getattr(row, 'reviewed_at', None) or getattr(row, 'updated_at', None) or row.created_at
            timeline.append({'event_type': label, 'timestamp': timestamp.isoformat(),
                             'actor_id': getattr(row, actor_field), 'description': description_fn(row)})
    for item in db.scalars(select(SocialAccount).where(SocialAccount.case_id == case_id)).all():
        timeline.append({'event_type': 'ACCOUNT_REGISTERED', 'timestamp': item.discovered_at.isoformat(),
                         'actor_id': None, 'description': f'{item.platform} public account {item.public_id}'})
    for item in db.scalars(select(PublicContent).where(PublicContent.case_id == case_id)).all():
        timeline.append({'event_type': 'PUBLIC_CONTENT_DOCUMENTED', 'timestamp': item.collected_at.isoformat(),
                         'actor_id': None, 'description': f'{item.platform} public URL {item.content_url}'})
    audit_rows = db.scalars(
        select(AuditEvent)
        .where(
            AuditEvent.institution_id == case.institution_id,
            AuditEvent.object_type == 'CASE',
            AuditEvent.object_id == str(case.id),
            AuditEvent.action.notin_(['CASE_REPORT_EXPORTED', 'CASE_REPORT_INTEGRITY_VERIFIED']),
        )
        .order_by(AuditEvent.created_at.asc())
        .limit(1000)
    ).all()
    for event in audit_rows:
        timeline.append({'event_type': event.action, 'timestamp': event.created_at.isoformat(),
                         'actor_id': event.actor_id, 'description': event.details or event.object_type})
    timeline.sort(key=lambda x: x['timestamp'])
    return timeline

# ------------------------- health, readiness, metrics -------------------------
@app.get('/health')
def health():
    return {'status': 'ok', 'service': 'smtii', 'version': app.version}

@app.get('/ready')
def ready(db: Session = Depends(get_db)):
    try:
        db.execute(select(1))
    except Exception:
        raise HTTPException(503, 'Database is unavailable')
    required = {
        'jwt_secret_32_chars_min': len(config.JWT_SECRET) >= 32 and config.JWT_SECRET != 'CHANGE-ME-IN-ENVIRONMENT',
        'bootstrap_token_32_chars_min': len(config.BOOTSTRAP_TOKEN) >= 32,
        'mfa_encryption_key_32_chars_min': len(config.MFA_ENCRYPTION_KEY) >= 32,
        'evidence_encryption_key_32_chars_min': len(config.EVIDENCE_ENCRYPTION_KEY) >= 32,
        'custody_hmac_key_32_chars_min': len(config.CUSTODY_HMAC_KEY) >= 32,
    }
    missing = [name for name, configured in required.items() if not configured]
    if missing:
        raise HTTPException(503, {'status': 'not_ready', 'missing_configuration': missing})
    return {'status': 'ready', 'service': 'smtii', 'version': app.version}

@app.get('/metrics')
def prometheus_metrics():
    lines = [
        '# HELP smtii_http_requests_total Total HTTP requests processed',
        '# TYPE smtii_http_requests_total counter',
        f"smtii_http_requests_total {METRICS['http_requests_total']}",
        '# HELP smtii_http_errors_total Total HTTP 5xx errors',
        '# TYPE smtii_http_errors_total counter',
        f"smtii_http_errors_total {METRICS['http_errors_total']}",
        '# HELP smtii_rate_limited_total Total rate-limited requests',
        '# TYPE smtii_rate_limited_total counter',
        f"smtii_rate_limited_total {METRICS['rate_limited_total']}",
    ]
    return PlainTextResponse('\n'.join(lines) + '\n', media_type='text/plain; version=0.0.4')

# ------------------------- authentication -------------------------
@app.post('/api/v1/auth/bootstrap-root')
def bootstrap_root(payload: BootstrapRoot, db: Session = Depends(get_db)):
    if not config.BOOTSTRAP_TOKEN:
        raise HTTPException(503, 'Root bootstrap is disabled; configure BOOTSTRAP_TOKEN securely')
    if not secrets.compare_digest(payload.bootstrap_token, config.BOOTSTRAP_TOKEN):
        raise HTTPException(403, 'Invalid bootstrap credential')
    if db.scalar(select(User).where(User.role == 'ROOT_OWNER')):
        raise HTTPException(409, 'The exclusive Root Owner already exists')
    if db.scalar(select(User).where(User.username == payload.username)):
        raise HTTPException(409, 'Username already exists')
    user = User(
        institution_id=None, username=payload.username,
        password_hash=hash_password(payload.password), role='ROOT_OWNER', active=True,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'The exclusive Root Owner already exists or username is taken')
    db.refresh(user)
    db.add(AuditEvent(
        institution_id=None, actor_id=user.id, action='ROOT_OWNER_BOOTSTRAPPED',
        object_type='USER', object_id=str(user.id), details='Initial exclusive Root Owner created',
    ))
    db.commit()
    return {'created': True, 'user_id': user.id, 'next_step': 'Sign in, enroll MFA, then verify MFA before administrative operations.'}

@app.post('/api/v1/auth/login')
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else ''
    ua = request.headers.get('user-agent', '')
    now = utcnow()

    # Login throttling per IP/username
    window_start = now - timedelta(seconds=config.LOGIN_THROTTLE_WINDOW_SECONDS)
    recent_failures = db.scalar(
        select(func.count()).select_from(LoginAttempt).where(
            LoginAttempt.username == payload.username,
            LoginAttempt.success.is_(False),
            LoginAttempt.created_at >= window_start,
        )
    ) or 0
    if recent_failures >= config.LOGIN_THROTTLE_MAX_ATTEMPTS:
        raise HTTPException(429, 'Too many failed login attempts; please try again later')

    user = db.scalar(select(User).where(User.username == payload.username))
    if not user or not user.active:
        db.add(LoginAttempt(username=payload.username, ip_address=ip, success=False, failure_reason='invalid_user'))
        db.commit()
        raise HTTPException(401, 'Invalid username or password')
    if user.locked_until:
        lock = user.locked_until if user.locked_until.tzinfo else user.locked_until.replace(tzinfo=timezone.utc)
        if lock > now:
            db.add(LoginAttempt(username=payload.username, ip_address=ip, success=False, failure_reason='account_locked'))
            db.commit()
            raise HTTPException(423, 'Account temporarily locked after repeated failures')
    if not verify_password(payload.password, user.password_hash):
        user.failed_login_count += 1
        if user.failed_login_count >= 7:
            user.locked_until = now + timedelta(minutes=15)
            user.failed_login_count = 0
        db.add(LoginAttempt(username=payload.username, ip_address=ip, success=False, failure_reason='invalid_password'))
        db.commit()
        raise HTTPException(401, 'Invalid username or password')

    used_recovery_code = False
    if user.mfa_enabled:
        if payload.recovery_code:
            if not consume_recovery_code(user, payload.recovery_code):
                user.failed_login_count += 1
                if user.failed_login_count >= 7:
                    user.locked_until = now + timedelta(minutes=15)
                    user.failed_login_count = 0
                db.add(LoginAttempt(username=payload.username, ip_address=ip, success=False, failure_reason='invalid_recovery_code'))
                db.commit()
                raise HTTPException(401, 'Invalid or already-used recovery code')
            used_recovery_code = True
        else:
            if not payload.totp_code:
                raise HTTPException(401, 'MFA_REQUIRED')
            secret = decrypt_secret(user.mfa_secret_enc or '')
            counter = verify_totp(secret, payload.totp_code, user.mfa_last_counter)
            if counter is None:
                user.failed_login_count += 1
                if user.failed_login_count >= 7:
                    user.locked_until = now + timedelta(minutes=15)
                    user.failed_login_count = 0
                db.add(LoginAttempt(username=payload.username, ip_address=ip, success=False, failure_reason='invalid_mfa'))
                db.commit()
                raise HTTPException(401, 'Invalid or reused MFA code')
            user.mfa_last_counter = counter

    user.failed_login_count = 0
    user.locked_until = None
    user.last_login_at = now
    db.add(LoginAttempt(username=payload.username, ip_address=ip, success=True, failure_reason=''))
    if used_recovery_code:
        db.add(AuditEvent(
            institution_id=user.institution_id, actor_id=user.id, action='MFA_RECOVERY_CODE_USED',
            object_type='USER', object_id=str(user.id), details='Single-use recovery code consumed at login',
        ))
    access_token, refresh_token, sess = create_session_and_tokens(
        db, user, mfa_verified=user.mfa_enabled, ip_address=ip, user_agent=ua,
    )
    return {
        'access_token': access_token,
        'refresh_token': refresh_token,
        'session_id': sess.id,
        'token_type': 'bearer',
        'expires_in': config.JWT_EXPIRE_MINUTES * 60,
        'mfa_enabled': user.mfa_enabled,
        'mfa_setup_required': user.role in PRIVILEGED_ROLES and not user.mfa_enabled,
        'used_recovery_code': used_recovery_code,
    }

@app.get('/api/v1/auth/me')
def me(user: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(User, user.id)
    backup_codes = json.loads(row.backup_codes_json or '[]')
    webauthn_creds = json.loads(row.webauthn_credentials_json or '[]')
    return {
        'id': row.id,
        'username': row.username,
        'role': row.role,
        'institution_id': row.institution_id,
        'mfa_enabled': row.mfa_enabled,
        'permissions': sorted(effective_permissions(db, row)),
        'backup_codes_remaining': len(backup_codes),
        'webauthn_count': len(webauthn_creds),
        'last_login_at': row.last_login_at.isoformat() if row.last_login_at else None,
    }

@app.post('/api/v1/auth/mfa/enroll')
def enroll_mfa(user: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(User, user.id)
    if row.mfa_enabled:
        raise HTTPException(409, 'MFA is already enabled')
    secret = generate_totp_secret()
    row.mfa_secret_enc = encrypt_secret(secret)
    db.commit()
    label = quote(f'Cyber Defense Platform:{row.username}')
    uri = f'otpauth://totp/{label}?secret={secret}&issuer=Cyber%20Defense%20Platform&algorithm=SHA1&digits=6&period=30'
    return {
        'secret': secret,
        'otpauth_uri': uri,
        'instruction': 'Add this secret to an authenticator app, then confirm using the current six-digit code. Store the secret securely until enrollment completes.',
    }

@app.post('/api/v1/auth/mfa/confirm')
def confirm_mfa(code: str = Form(...), user: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(User, user.id)
    if not row.mfa_secret_enc:
        raise HTTPException(400, 'Start MFA enrollment first')
    counter = verify_totp(decrypt_secret(row.mfa_secret_enc), code, row.mfa_last_counter)
    if counter is None:
        raise HTTPException(400, 'Invalid MFA code')
    plain_codes, hashed_codes = generate_recovery_codes(10)
    row.mfa_enabled = True
    row.mfa_last_counter = counter
    row.backup_codes_json = json.dumps(hashed_codes)
    db.commit()
    audit(db, user, 'MFA_ENABLED', 'USER', user.id, 'TOTP enrolled and 10 hashed recovery codes generated')
    return {
        'mfa_enabled': True,
        'recovery_codes': plain_codes,
        'message': 'MFA enabled. Store the recovery codes offline, then sign in again with a fresh authenticator code.',
    }

# ------------------------- institutions and RBAC -------------------------
@app.get('/api/v1/admin/roles')
def list_roles(user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR'))):
    return {
        'roles': ['ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'INVESTIGATOR',
                  'EVIDENCE_OFFICER', 'LEGAL_REVIEWER', 'PLATFORM_REPORT_OFFICER', 'AUDITOR', 'READ_ONLY'],
        'role_permissions': ROLE_PERMISSIONS,
        'root_owner_rule': 'Exactly one Root Owner is created through one-time bootstrap; it cannot be assigned or changed through user administration.',
    }

@app.post('/api/v1/institutions')
def create_institution(
    payload: InstitutionCreate, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER')),
):
    row = Institution(code=payload.code.upper(), name=payload.name, retention_days_default=payload.retention_days_default)
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'Institution code or name already exists')
    db.refresh(row)
    audit(db, user, 'INSTITUTION_CREATED', 'INSTITUTION', row.id)
    return {'id': row.id, 'code': row.code, 'name': row.name, 'active': row.active, 'retention_days_default': row.retention_days_default}

@app.get('/api/v1/institutions')
def list_institutions(db: Session = Depends(get_db), user: Principal = Depends(require_roles('ROOT_OWNER'))):
    rows = db.scalars(select(Institution).order_by(Institution.name)).all()
    return [
        {'id': x.id, 'code': x.code, 'name': x.name, 'active': x.active,
         'retention_days_default': x.retention_days_default, 'created_at': x.created_at.isoformat()}
        for x in rows
    ]

@app.patch('/api/v1/institutions/{institution_id}')
def update_institution(
    institution_id: int, payload: InstitutionUpdate, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER')),
):
    row = db.get(Institution, institution_id)
    if not row:
        raise HTTPException(404, 'Institution not found')
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, key, value)
    db.commit()
    audit(db, user, 'INSTITUTION_UPDATED', 'INSTITUTION', row.id)
    return {'id': row.id, 'code': row.code, 'name': row.name, 'active': row.active, 'retention_days_default': row.retention_days_default}

@app.post('/api/v1/admin/users')
def create_user(
    payload: UserCreate, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR')),
):
    inst = db.get(Institution, payload.institution_id)
    if not inst or not inst.active:
        raise HTTPException(404, 'Active institution not found')
    if not is_root(user) and user.institution_id != payload.institution_id:
        raise HTTPException(403, 'Cannot create users for another institution')
    if db.scalar(select(User).where(User.username == payload.username)):
        raise HTTPException(409, 'Username already exists')
    row = User(
        institution_id=payload.institution_id, username=payload.username,
        password_hash=hash_password(payload.password), role=payload.role,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    audit(db, user, 'USER_CREATED', 'USER', row.id, payload.role)
    return {'id': row.id, 'username': row.username, 'role': row.role, 'mfa_required': row.role in PRIVILEGED_ROLES}

@app.get('/api/v1/admin/users')
def list_users(db: Session = Depends(get_db), user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER'))):
    q = select(User).order_by(User.username)
    if not is_root(user):
        q = q.where(User.institution_id == user.institution_id)
    return [
        {'id': x.id, 'username': x.username, 'role': x.role, 'institution_id': x.institution_id,
         'active': x.active, 'mfa_enabled': x.mfa_enabled,
         'last_login_at': x.last_login_at.isoformat() if x.last_login_at else None}
        for x in db.scalars(q).all()
    ]

@app.patch('/api/v1/admin/users/{user_id}/role')
def update_user_role(
    user_id: int, payload: UserRoleUpdate, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR')),
):
    target = db.get(User, user_id)
    if not target or (not is_root(user) and target.institution_id != user.institution_id):
        raise HTTPException(404, 'User not found')
    if target.role == 'ROOT_OWNER':
        raise HTTPException(403, 'Root Owner role is immutable')
    if user.id == target.id:
        raise HTTPException(403, 'Self-role modification is prohibited')
    target.role = payload.role
    db.commit()
    audit(db, user, 'USER_ROLE_CHANGED', 'USER', target.id, payload.role)
    return {'id': target.id, 'role': target.role}

@app.patch('/api/v1/admin/users/{user_id}/active')
def set_user_active(
    user_id: int, active: bool = Query(...), db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR')),
):
    target = db.get(User, user_id)
    if not target or (not is_root(user) and target.institution_id != user.institution_id):
        raise HTTPException(404, 'User not found')
    if target.role == 'ROOT_OWNER' or target.id == user.id:
        raise HTTPException(403, 'Cannot deactivate Root Owner or yourself')
    target.active = active
    db.commit()
    audit(db, user, 'USER_ACTIVE_CHANGED', 'USER', target.id, str(active))
    return {'id': target.id, 'active': target.active}

# ------------------------- case management -------------------------
@app.post('/api/v1/cases')
def create_case(
    payload: CaseCreate, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'INVESTIGATOR')),
):
    if user.institution_id is None and not is_root(user):
        raise HTTPException(403, 'Institution membership required')
    if db.scalar(select(Case).where(Case.reference == payload.reference)):
        raise HTTPException(409, 'Case reference already exists')
    if is_root(user):
        raise HTTPException(422, 'Root Owner must select an institution through the institution-scoped creation endpoint')
    case = Case(**payload.model_dump(), institution_id=user.institution_id, created_by_id=user.id)
    db.add(case)
    db.commit()
    db.refresh(case)
    audit(db, user, 'CASE_CREATED', 'CASE', case.id)
    return {'id': case.id, 'reference': case.reference, 'status': case.status}

@app.post('/api/v1/institutions/{institution_id}/cases')
def root_create_case(
    institution_id: int, payload: CaseCreate, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER')),
):
    inst = db.get(Institution, institution_id)
    if not inst or not inst.active:
        raise HTTPException(404, 'Active institution not found')
    if db.scalar(select(Case).where(Case.reference == payload.reference)):
        raise HTTPException(409, 'Case reference already exists')
    case = Case(**payload.model_dump(), institution_id=institution_id, created_by_id=user.id)
    db.add(case)
    db.commit()
    db.refresh(case)
    audit(db, user, 'CASE_CREATED', 'CASE', case.id)
    return {'id': case.id, 'reference': case.reference, 'status': case.status}

@app.get('/api/v1/cases')
def list_cases(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    status: str | None = None,
    category: str | None = None,
    severity: str | None = None,
    priority: str | None = None,
    assigned_to_id: int | None = None,
    institution_id: int | None = None,
    q: str | None = None,
    db: Session = Depends(get_db),
    user: Principal = Depends(require_authenticated),
):
    query = visible_cases_query(select(Case), user)
    if status:
        query = query.where(Case.status == status)
    if category:
        query = query.where(Case.category == category)
    if severity:
        query = query.where(Case.severity == severity)
    if priority:
        query = query.where(Case.priority == priority)
    if assigned_to_id is not None:
        query = query.where(Case.assigned_to_id == assigned_to_id)
    if institution_id is not None and is_root(user):
        query = query.where(Case.institution_id == institution_id)
    if q and q.strip():
        like = f'%{q.strip()}%'
        query = query.where(or_(Case.reference.ilike(like), Case.title.ilike(like), Case.description.ilike(like)))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(query.order_by(Case.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return {
        'items': [{
            'id': x.id, 'reference': x.reference, 'title': x.title, 'category': x.category,
            'severity': x.severity, 'priority': x.priority, 'status': x.status,
            'institution_id': x.institution_id, 'assigned_to_id': x.assigned_to_id,
            'supervisor_id': x.supervisor_id, 'legal_reviewer_id': x.legal_reviewer_id,
            'created_at': x.created_at.isoformat(),
        } for x in rows],
        'page': page, 'page_size': page_size, 'total': total,
    }

@app.get('/api/v1/cases/{case_id}')
def case_detail(case_id: int, db: Session = Depends(get_db), user: Principal = Depends(require_authenticated)):
    c = get_case(db, case_id, user)
    return {
        'id': c.id, 'reference': c.reference, 'title': c.title, 'description': c.description,
        'institution_id': c.institution_id, 'category': c.category, 'severity': c.severity,
        'priority': c.priority, 'status': c.status, 'assigned_to_id': c.assigned_to_id,
        'supervisor_id': c.supervisor_id, 'legal_reviewer_id': c.legal_reviewer_id,
        'closure_requested_by_id': c.closure_requested_by_id,
        'closure_approved_by_id': c.closure_approved_by_id,
        'closure_reason': c.closure_reason,
        'created_at': c.created_at.isoformat(), 'updated_at': c.updated_at.isoformat(),
    }

@app.patch('/api/v1/cases/{case_id}/status')
def update_case_status(
    case_id: int, payload: CaseStatusUpdate, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'INVESTIGATOR')),
):
    c = get_case(db, case_id, user)
    if c.status == 'CLOSED' and payload.status != 'CLOSED' and user.role not in ('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER'):
        raise HTTPException(403, 'Only supervisory roles may reopen a closed case')
    allowed_transitions = {
        'NEW': {'TRIAGED', 'UNDER_INVESTIGATION', 'REJECTED'},
        'TRIAGED': {'UNDER_INVESTIGATION', 'AWAITING_EVIDENCE', 'REJECTED'},
        'UNDER_INVESTIGATION': {'AWAITING_EVIDENCE', 'AWAITING_PLATFORM_RESPONSE', 'UNDER_LEGAL_REVIEW', 'ESCALATED', 'RESOLVED', 'REJECTED'},
        'AWAITING_EVIDENCE': {'UNDER_INVESTIGATION', 'ESCALATED', 'RESOLVED'},
        'AWAITING_PLATFORM_RESPONSE': {'UNDER_INVESTIGATION', 'ESCALATED', 'RESOLVED'},
        'UNDER_LEGAL_REVIEW': {'ESCALATED', 'RESOLVED', 'UNDER_INVESTIGATION'},
        'ESCALATED': {'UNDER_LEGAL_REVIEW', 'UNDER_INVESTIGATION', 'RESOLVED'},
        'RESOLVED': {'CLOSED', 'UNDER_INVESTIGATION'},
        'CLOSED': {'UNDER_INVESTIGATION'},
        'REJECTED': {'UNDER_INVESTIGATION'},
    }
    if payload.status != c.status and payload.status not in allowed_transitions.get(c.status, set()):
        raise HTTPException(409, f'Invalid case status transition: {c.status} -> {payload.status}')
    if payload.status == 'CLOSED':
        if not payload.reason.strip():
            raise HTTPException(422, 'Closure reason is required')
        if user.role not in {'ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER'}:
            raise HTTPException(403, 'Use the closure request and supervisor approval workflow')
        if c.closure_requested_by_id is None or c.closure_requested_by_id == user.id:
            raise HTTPException(409, 'Independent closure request and approval are required')
        c.closure_approved_by_id = user.id
        c.closure_reason = payload.reason
    c.status = payload.status
    c.updated_at = utcnow()
    db.commit()
    audit(db, user, 'CASE_STATUS_CHANGED', 'CASE', c.id, f'{payload.status}:{payload.reason}')
    return {'id': c.id, 'status': c.status}

@app.post('/api/v1/cases/{case_id}/closure-request')
def request_case_closure(
    case_id: int, payload: ClosureRequest, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'INVESTIGATOR')),
):
    case = get_case(db, case_id, user)
    if case.status == 'CLOSED':
        raise HTTPException(409, 'Case is already closed')
    case.closure_requested_by_id = user.id
    case.closure_reason = payload.reason
    case.status = 'RESOLVED'
    db.commit()
    audit(db, user, 'CASE_CLOSURE_REQUESTED', 'CASE', case.id, payload.reason)
    return {'id': case.id, 'status': case.status, 'closure_requested': True}

@app.post('/api/v1/cases/{case_id}/close-approval')
def approve_case_closure(
    case_id: int, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER')),
):
    case = get_case(db, case_id, user)
    if case.status != 'RESOLVED' or case.closure_requested_by_id is None:
        raise HTTPException(409, 'No pending closure request')
    if case.closure_requested_by_id == user.id:
        raise HTTPException(403, 'Separation of duties: requester cannot approve own closure')
    case.closure_approved_by_id = user.id
    case.status = 'CLOSED'
    case.updated_at = utcnow()
    db.commit()
    audit(db, user, 'CASE_CLOSED_APPROVED', 'CASE', case.id, 'Independent supervisor approval')
    return {'id': case.id, 'status': case.status, 'approved_by_id': user.id}

@app.post('/api/v1/cases/{case_id}/transfer')
def transfer_case(
    case_id: int, payload: CaseTransferRequest, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER')),
):
    c = get_case(db, case_id, user)
    target_inst_id = c.institution_id
    if payload.new_institution_id is not None and payload.new_institution_id != c.institution_id:
        if not is_root(user):
            raise HTTPException(403, 'Only Root Owner may transfer a case across institutions')
        inst = db.get(Institution, payload.new_institution_id)
        if not inst or not inst.active:
            raise HTTPException(404, 'Target active institution not found')
        target_inst_id = inst.id
        c.institution_id = target_inst_id
        c.assigned_to_id = None
        c.supervisor_id = None
        c.legal_reviewer_id = None
    if payload.new_assigned_to_id is not None:
        t = db.get(User, payload.new_assigned_to_id)
        if not t or not t.active or t.institution_id != target_inst_id or t.role not in {'INVESTIGATOR', 'EVIDENCE_OFFICER'}:
            raise HTTPException(422, 'Invalid new_assigned_to_id for target institution')
        c.assigned_to_id = t.id
    if payload.new_supervisor_id is not None:
        s = db.get(User, payload.new_supervisor_id)
        if not s or not s.active or s.institution_id != target_inst_id or s.role not in {'SECURITY_DIRECTOR', 'CASE_MANAGER'}:
            raise HTTPException(422, 'Invalid new_supervisor_id for target institution')
        c.supervisor_id = s.id
    c.updated_at = utcnow()
    db.commit()
    audit(db, user, 'CASE_TRANSFERRED', 'CASE', c.id, f'inst={c.institution_id};assigned={c.assigned_to_id};reason={payload.reason}')
    return {'id': c.id, 'institution_id': c.institution_id, 'assigned_to_id': c.assigned_to_id, 'supervisor_id': c.supervisor_id}

@app.post('/api/v1/cases/{case_id}/links')
def link_cases(
    case_id: int, payload: CaseLinkCreate, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'INVESTIGATOR')),
):
    if case_id == payload.target_case_id:
        raise HTTPException(422, 'Cannot link a case to itself')
    src = get_case(db, case_id, user)
    tgt = get_case(db, payload.target_case_id, user)
    if src.institution_id != tgt.institution_id:
        raise HTTPException(403, 'Cannot link cases across institutions')
    link = CaseLink(
        institution_id=src.institution_id, source_case_id=src.id, target_case_id=tgt.id,
        link_type=payload.link_type, reason=payload.reason, created_by_id=user.id,
    )
    db.add(link)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'Case link already exists')
    db.refresh(link)
    audit(db, user, 'CASE_LINKED', 'CASE', src.id, f'target={tgt.id}:{payload.link_type}')
    return {'id': link.id, 'source_case_id': link.source_case_id, 'target_case_id': link.target_case_id, 'link_type': link.link_type}

@app.get('/api/v1/cases/{case_id}/links')
def list_case_links(case_id: int, db: Session = Depends(get_db), user: Principal = Depends(require_authenticated)):
    get_case(db, case_id, user)
    rows = db.scalars(
        select(CaseLink).where((CaseLink.source_case_id == case_id) | (CaseLink.target_case_id == case_id))
    ).all()
    return {'items': [
        {'id': x.id, 'source_case_id': x.source_case_id, 'target_case_id': x.target_case_id,
         'link_type': x.link_type, 'reason': x.reason, 'created_at': x.created_at.isoformat()}
        for x in rows
    ]}

@app.get('/api/v1/cases/{case_id}/history')
def case_history(case_id: int, db: Session = Depends(get_db), user: Principal = Depends(require_authenticated)):
    case = get_case(db, case_id, user)
    rows = db.scalars(
        select(AuditEvent).where(
            AuditEvent.institution_id == case.institution_id,
            AuditEvent.object_type == 'CASE',
            AuditEvent.object_id == str(case.id),
        ).order_by(AuditEvent.created_at.desc()).limit(200)
    ).all()
    return {'items': [
        {'id': x.id, 'actor_id': x.actor_id, 'action': x.action, 'details': x.details, 'created_at': x.created_at.isoformat()}
        for x in rows
    ]}

@app.post('/api/v1/cases/{case_id}/notes')
def add_case_note(
    case_id: int, payload: CaseNoteCreate, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'INVESTIGATOR', 'LEGAL_REVIEWER', 'EVIDENCE_OFFICER')),
):
    case = get_case(db, case_id, user)
    note = CaseNote(institution_id=case.institution_id, case_id=case_id, author_id=user.id, body=payload.body)
    db.add(note)
    db.commit()
    db.refresh(note)
    audit(db, user, 'CASE_INTERNAL_NOTE_ADDED', 'CASE_NOTE', note.id)
    return {'id': note.id, 'visibility': note.visibility, 'created_at': note.created_at.isoformat()}

@app.get('/api/v1/cases/{case_id}/notes')
def list_case_notes(
    case_id: int, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'INVESTIGATOR', 'LEGAL_REVIEWER', 'EVIDENCE_OFFICER', 'AUDITOR')),
):
    get_case(db, case_id, user)
    rows = db.scalars(select(CaseNote).where(CaseNote.case_id == case_id).order_by(CaseNote.created_at.asc())).all()
    return {'items': [
        {'id': x.id, 'author_id': x.author_id, 'body': x.body, 'visibility': x.visibility, 'created_at': x.created_at.isoformat()}
        for x in rows
    ]}

@app.patch('/api/v1/cases/{case_id}/assignment')
def assign_case(
    case_id: int, payload: AssignmentUpdate, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER')),
):
    c = get_case(db, case_id, user)
    allowed_assignment_roles = {
        'assigned_to_id': {'INVESTIGATOR', 'EVIDENCE_OFFICER'},
        'supervisor_id': {'SECURITY_DIRECTOR', 'CASE_MANAGER'},
        'legal_reviewer_id': {'LEGAL_REVIEWER'},
    }
    for field, target_id in payload.model_dump(exclude={'reason'}, exclude_unset=True).items():
        if target_id is not None:
            target = db.get(User, target_id)
            if not target or target.institution_id != c.institution_id or not target.active:
                raise HTTPException(422, f'Invalid {field}: user must be active and belong to the case institution')
            if target.role not in allowed_assignment_roles[field]:
                raise HTTPException(422, f'Invalid {field}: role {target.role} is not allowed for this assignment')
        setattr(c, field, target_id)
    c.updated_at = utcnow()
    db.commit()
    audit(db, user, 'CASE_ASSIGNMENT_CHANGED', 'CASE', c.id, payload.reason)
    return {'id': c.id, 'assigned_to_id': c.assigned_to_id, 'supervisor_id': c.supervisor_id, 'legal_reviewer_id': c.legal_reviewer_id}

# ------------------------- social accounts and public content -------------------------
@app.post('/api/v1/cases/{case_id}/accounts')
def add_account(
    case_id: int, payload: AccountCreate, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'INVESTIGATOR')),
):
    case = get_case(db, case_id, user)
    duplicate = db.scalar(select(SocialAccount).where(
        SocialAccount.institution_id == case.institution_id,
        SocialAccount.platform == payload.platform,
        (SocialAccount.public_id == payload.public_id) | (SocialAccount.profile_url == payload.profile_url),
    ))
    if duplicate:
        raise HTTPException(409, 'Duplicate public identifier or profile URL in this institution')
    item = SocialAccount(institution_id=case.institution_id, case_id=case_id, **payload.model_dump())
    db.add(item)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'Duplicate public account identifier for this institution')
    db.refresh(item)
    audit(db, user, 'SOCIAL_ACCOUNT_REGISTERED', 'ACCOUNT', item.id)
    return {'id': item.id, 'verification_status': item.verification_status, 'impersonation_assessment': item.impersonation_assessment}

@app.get('/api/v1/cases/{case_id}/accounts')
def list_accounts(case_id: int, db: Session = Depends(get_db), user: Principal = Depends(require_authenticated)):
    get_case(db, case_id, user)
    rows = db.scalars(select(SocialAccount).where(SocialAccount.case_id == case_id)).all()
    return [
        {'id': x.id, 'case_id': x.case_id, 'platform': x.platform, 'profile_url': x.profile_url,
         'public_id': x.public_id, 'username': x.username, 'display_name': x.display_name,
         'verification_status': x.verification_status, 'impersonation_assessment': x.impersonation_assessment,
         'notes': x.notes, 'discovered_at': x.discovered_at.isoformat()}
        for x in rows
    ]

@app.get('/api/v1/accounts')
def list_all_accounts(
    platform: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    user: Principal = Depends(require_authenticated),
):
    accessible_ids = set(db.scalars(visible_cases_query(select(Case.id), user)).all())
    if not accessible_ids:
        return {'items': [], 'page': page, 'page_size': page_size, 'total': 0}
    q = select(SocialAccount).where(SocialAccount.case_id.in_(accessible_ids))
    if platform:
        q = q.where(SocialAccount.platform == platform)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.scalars(q.order_by(SocialAccount.discovered_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return {
        'items': [
            {'id': x.id, 'case_id': x.case_id, 'platform': x.platform, 'profile_url': x.profile_url,
             'public_id': x.public_id, 'username': x.username, 'display_name': x.display_name,
             'verification_status': x.verification_status, 'impersonation_assessment': x.impersonation_assessment}
            for x in rows
        ],
        'page': page, 'page_size': page_size, 'total': total,
    }

@app.post('/api/v1/institutions/{institution_id}/official-accounts')
def register_official_account(
    institution_id: int, payload: OfficialAccountCreate, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR')),
):
    inst = db.get(Institution, institution_id)
    if not inst or not inst.active:
        raise HTTPException(404, 'Active institution not found')
    if not is_root(user) and user.institution_id != institution_id:
        raise HTTPException(403, 'Cannot manage another institution registry')
    item = OfficialAccount(institution_id=institution_id, verified_by_id=user.id, **payload.model_dump())
    db.add(item)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'Official account already registered')
    db.refresh(item)
    audit(db, user, 'OFFICIAL_ACCOUNT_REGISTERED', 'OFFICIAL_ACCOUNT', item.id)
    return {'id': item.id, 'active': item.active, 'verification_reference': item.verification_reference}

@app.get('/api/v1/institutions/{institution_id}/official-accounts')
def list_official_accounts(
    institution_id: int, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'INVESTIGATOR', 'AUDITOR')),
):
    if not is_root(user) and user.institution_id != institution_id:
        raise HTTPException(404, 'Institution not found')
    rows = db.scalars(select(OfficialAccount).where(
        OfficialAccount.institution_id == institution_id, OfficialAccount.active.is_(True)
    )).all()
    return [
        {'id': x.id, 'platform': x.platform, 'official_url': x.official_url, 'public_id': x.public_id,
         'display_name': x.display_name, 'verification_reference': x.verification_reference}
        for x in rows
    ]

@app.post('/api/v1/accounts/{account_id}/assess-impersonation')
def assess_impersonation(
    account_id: int, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'INVESTIGATOR')),
):
    q = select(SocialAccount).where(SocialAccount.id == account_id)
    if not is_root(user):
        q = q.where(SocialAccount.institution_id == user.institution_id)
    account = db.scalar(q)
    if not account:
        raise HTTPException(404, 'Account not found')
    get_case(db, account.case_id, user)
    registry = db.scalars(select(OfficialAccount).where(
        OfficialAccount.institution_id == account.institution_id,
        OfficialAccount.platform == account.platform,
        OfficialAccount.active.is_(True),
    )).all()
    exact = next((x for x in registry if x.public_id == account.public_id or x.official_url.rstrip('/') == account.profile_url.rstrip('/')), None)
    same_name = next((x for x in registry if x.display_name and x.display_name.casefold() == account.display_name.casefold() and x.public_id != account.public_id), None)
    if exact:
        assessment = 'OFFICIAL_REGISTRY_MATCH'
        verification = 'VERIFIED_OFFICIAL'
        explanation = 'The public identifier or exact profile URL matches the institution-controlled official registry.'
    elif same_name:
        assessment = 'POTENTIAL_IMPERSONATION_REVIEW'
        verification = 'UNVERIFIED'
        explanation = 'A display name matches an official registry entry, but the public identifier differs. This is only a lead for human review.'
    else:
        assessment = 'NO_REGISTRY_MATCH_UNVERIFIED'
        verification = 'UNVERIFIED'
        explanation = 'No exact official registry match was found. This does not establish impersonation or account identity.'
    account.impersonation_assessment = assessment
    account.verification_status = verification
    db.commit()
    audit(db, user, 'IMPERSONATION_ASSESSMENT_RECORDED', 'ACCOUNT', account.id, assessment)
    return {
        'account_id': account.id, 'assessment': assessment, 'verification_status': verification,
        'explanation': explanation, 'human_review_required': True,
    }

@app.post('/api/v1/cases/{case_id}/public-content')
def add_public_content(
    case_id: int, payload: PublicContentCreate, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'INVESTIGATOR')),
):
    case = get_case(db, case_id, user)
    if payload.collection_method != 'INVESTIGATOR_SUBMITTED':
        adapter = get_platform_adapter(payload.platform)
        if not adapter.is_api_configured():
            raise HTTPException(403, 'Only investigator-submitted public content is accepted until a verified authorized integration is configured')
    if payload.account_id:
        account = db.scalar(select(SocialAccount).where(SocialAccount.id == payload.account_id, SocialAccount.case_id == case_id))
        if not account:
            raise HTTPException(404, 'Account not found in this case')
    item = PublicContent(
        institution_id=case.institution_id,
        case_id=case_id,
        account_id=payload.account_id,
        platform=payload.platform,
        content_type=payload.content_type,
        content_url=payload.content_url,
        text_excerpt=payload.text_excerpt,
        media_urls_json=json.dumps(payload.media_urls, ensure_ascii=False),
        external_links_json=json.dumps(payload.external_links, ensure_ascii=False),
        interaction_metrics_json=json.dumps(payload.interaction_metrics, ensure_ascii=False),
        published_at=parse_iso(payload.published_at),
        collection_method=payload.collection_method,
        collection_source=payload.collection_source,
        collection_limitations=payload.collection_limitations,
        source_status='USER_SUBMITTED' if payload.collection_method == 'INVESTIGATOR_SUBMITTED' else 'AUTHORIZED_API_COLLECTED',
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    audit(db, user, 'PUBLIC_CONTENT_DOCUMENTED', 'PUBLIC_CONTENT', item.id)
    return {'id': item.id, 'content_type': item.content_type, 'source_status': item.source_status, 'collected_at': item.collected_at.isoformat()}

@app.get('/api/v1/cases/{case_id}/public-content')
def list_public_content(case_id: int, db: Session = Depends(get_db), user: Principal = Depends(require_authenticated)):
    get_case(db, case_id, user)
    rows = db.scalars(select(PublicContent).where(PublicContent.case_id == case_id).order_by(PublicContent.collected_at.desc())).all()
    return [
        {'id': x.id, 'case_id': x.case_id, 'platform': x.platform, 'content_type': x.content_type,
         'content_url': x.content_url, 'text_excerpt': x.text_excerpt,
         'media_urls': json.loads(x.media_urls_json or '[]'),
         'external_links': json.loads(x.external_links_json or '[]'),
         'interaction_metrics': json.loads(x.interaction_metrics_json or '{}'),
         'collection_method': x.collection_method, 'collection_source': x.collection_source,
         'collection_limitations': x.collection_limitations,
         'source_status': x.source_status, 'collected_at': x.collected_at.isoformat()}
        for x in rows
    ]

# ------------------------- evidence vault and custody -------------------------
@app.post('/api/v1/cases/{case_id}/evidence')
async def upload_evidence(
    case_id: int,
    file: UploadFile = File(...),
    source_url: str = Form(''),
    collection_method: str = Form('USER_SUBMITTED'),
    db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'INVESTIGATOR', 'EVIDENCE_OFFICER')),
):
    case = get_case(db, case_id, user)
    mime = (file.content_type or '').lower()
    if mime not in ALLOWED_MIME_TYPES:
        raise HTTPException(415, 'Unsupported media type')
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, 'File too large')
    if not data:
        raise HTTPException(400, 'Empty evidence file')
    if not config.EVIDENCE_ENCRYPTION_KEY or not config.CUSTODY_HMAC_KEY:
        raise HTTPException(503, 'Evidence encryption and custody keys must be configured')
    if not validate_file_signature(mime, data):
        raise HTTPException(415, 'File signature does not match declared media type')
    if collection_method != 'USER_SUBMITTED':
        raise HTTPException(403, 'Collection provenance can only be assigned by a configured authorized integration; this endpoint accepts user-submitted evidence')

    scan = scan_evidence_bytes(data, mime)
    if not scan.clean:
        audit(db, user, 'EVIDENCE_UPLOAD_BLOCKED_MALWARE', 'CASE', case_id, f'{scan.scanner}:{scan.signature}:{scan.details}')
        raise HTTPException(422, f'Evidence upload rejected by malware scanner ({scan.scanner}): {scan.signature or scan.details}')

    item = Evidence(
        institution_id=case.institution_id,
        case_id=case_id,
        original_filename=Path(file.filename or 'evidence').name[:255],
        mime_type=mime,
        size_bytes=len(data),
        sha256=sha256_bytes(data),
        storage_path='PENDING',
        malware_scan_status=scan.status,
        malware_scanner=scan.scanner,
        source_url=source_url[:2000],
        collection_method=collection_method,
        collected_by_id=user.id,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    try:
        descriptor = save_evidence_with_descriptor(item.id, data)
        item.storage_path = descriptor.storage_path
        item.storage_backend = descriptor.storage_backend
        item.worm_immutable = descriptor.worm_immutable
        db.commit()
        append_custody_event(db, item, user, 'COLLECTED', f'Original bytes received; SHA-256={item.sha256}; scan={scan.status}')
        append_custody_event(db, item, user, 'UPLOADED', f'Encrypted and persisted to {descriptor.storage_backend} (worm_immutable={descriptor.worm_immutable})')
        audit(db, user, 'EVIDENCE_UPLOADED', 'EVIDENCE', item.id, item.sha256)
    except Exception as exc:
        db.rollback()
        raise HTTPException(500, 'Evidence persistence failed; preserve operator logs and reconcile the orphaned record') from exc
    return {
        'id': item.id,
        'sha256': item.sha256,
        'size_bytes': item.size_bytes,
        'collection_method': item.collection_method,
        'storage_backend': item.storage_backend,
        'worm_immutable': bool(item.worm_immutable),
        'malware_scan_status': item.malware_scan_status,
        'integrity_status': 'HASH_RECORDED',
    }

@app.get('/api/v1/cases/{case_id}/evidence')
def list_evidence(
    case_id: int, page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db), user: Principal = Depends(require_authenticated),
):
    get_case(db, case_id, user)
    q = select(Evidence).where(Evidence.case_id == case_id)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.scalars(q.order_by(Evidence.id.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    for ev in rows:
        append_custody_event(db, ev, user, 'VIEWED', 'Evidence metadata viewed')
    return {
        'items': [{
            'id': x.id, 'case_id': x.case_id, 'filename': x.original_filename, 'mime_type': x.mime_type,
            'size_bytes': x.size_bytes, 'sha256': x.sha256, 'storage_backend': x.storage_backend,
            'worm_immutable': bool(x.worm_immutable), 'malware_scan_status': x.malware_scan_status,
            'legal_hold': bool(x.legal_hold), 'sealed': bool(x.sealed), 'created_at': x.created_at.isoformat(),
        } for x in rows],
        'page': page, 'page_size': page_size, 'total': total,
    }

@app.get('/api/v1/evidence/{evidence_id}/download')
def download_evidence(
    evidence_id: int, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'INVESTIGATOR', 'EVIDENCE_OFFICER', 'LEGAL_REVIEWER', 'AUDITOR')),
):
    ev = get_evidence(db, evidence_id, user)
    if not verify_file(ev.storage_path, ev.sha256):
        audit(db, user, 'EVIDENCE_DOWNLOAD_BLOCKED_INTEGRITY_FAILURE', 'EVIDENCE', ev.id)
        raise HTTPException(409, 'Evidence integrity verification failed; download blocked')
    append_custody_event(db, ev, user, 'EXPORTED', 'Original evidence bytes decrypted and exported for authorized download')
    audit(db, user, 'EVIDENCE_EXPORTED', 'EVIDENCE', ev.id, ev.sha256)
    try:
        original = read_evidence(ev.storage_path)
    except Exception:
        raise HTTPException(409, 'Evidence decryption failed; download blocked')
    headers = {'Content-Disposition': f"attachment; filename*=UTF-8''{quote(ev.original_filename)}"}
    return Response(original, media_type=ev.mime_type, headers=headers)

@app.post('/api/v1/evidence/{evidence_id}/verify')
def verify_evidence(
    evidence_id: int, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'INVESTIGATOR', 'EVIDENCE_OFFICER', 'AUDITOR')),
):
    ev = get_evidence(db, evidence_id, user)
    result = custody_verification(db, ev)
    append_custody_event(db, ev, user, 'VERIFIED', 'Integrity check completed; result=' + ('PASS' if result['file_sha256_valid'] and result['custody_chain_valid'] else 'FAIL'))
    result = custody_verification(db, ev)
    audit(db, user, 'EVIDENCE_INTEGRITY_CHECKED', 'EVIDENCE', ev.id, json.dumps(result, ensure_ascii=False))
    return result

@app.post('/api/v1/evidence/{evidence_id}/checkpoint')
def create_custody_checkpoint(
    evidence_id: int, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'EVIDENCE_OFFICER', 'AUDITOR')),
):
    ev = get_evidence(db, evidence_id, user)
    chain = custody_verification(db, ev)
    if not chain['custody_chain_valid'] or not chain['file_sha256_valid']:
        raise HTTPException(409, 'Cannot checkpoint evidence with failed integrity or chain verification')
    ts = utcnow()
    sig, sink_path = write_external_checkpoint(ev.id, chain['event_count'], chain['head_hash'], ts.isoformat())
    cp = CustodyCheckpoint(
        institution_id=ev.institution_id,
        evidence_id=ev.id,
        sequence_no=chain['event_count'],
        head_hash=chain['head_hash'],
        checkpoint_signature=sig,
        external_sink_path=sink_path,
        created_by_id=user.id,
        created_at=ts,
    )
    db.add(cp)
    db.commit()
    db.refresh(cp)
    audit(db, user, 'CUSTODY_CHECKPOINT_CREATED', 'EVIDENCE', ev.id, f'seq={cp.sequence_no};sig={sig[:16]}')
    return {
        'id': cp.id, 'evidence_id': ev.id, 'sequence_no': cp.sequence_no,
        'head_hash': cp.head_hash, 'checkpoint_signature': cp.checkpoint_signature,
        'external_sink_path': cp.external_sink_path, 'created_at': cp.created_at.isoformat(),
    }

@app.get('/api/v1/evidence/{evidence_id}/checkpoints')
def list_custody_checkpoints(
    evidence_id: int, db: Session = Depends(get_db),
    user: Principal = Depends(require_authenticated),
):
    ev = get_evidence(db, evidence_id, user)
    rows = db.scalars(select(CustodyCheckpoint).where(CustodyCheckpoint.evidence_id == ev.id).order_by(CustodyCheckpoint.sequence_no.desc())).all()
    return {'items': [
        {'id': x.id, 'sequence_no': x.sequence_no, 'head_hash': x.head_hash,
         'checkpoint_signature': x.checkpoint_signature, 'created_at': x.created_at.isoformat()}
        for x in rows
    ]}

@app.get('/api/v1/evidence/{evidence_id}/manifest')
def evidence_manifest(
    evidence_id: int, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'INVESTIGATOR', 'EVIDENCE_OFFICER', 'LEGAL_REVIEWER', 'AUDITOR')),
):
    ev = get_evidence(db, evidence_id, user)
    result = custody_verification(db, ev)
    append_custody_event(db, ev, user, 'REVIEWED', 'Evidence integrity manifest generated')
    manifest = {
        'manifest_version': '1.1',
        'evidence_id': ev.id,
        'case_id': ev.case_id,
        'original_filename': ev.original_filename,
        'mime_type': ev.mime_type,
        'size_bytes': ev.size_bytes,
        'sha256_original_bytes': ev.sha256,
        'storage_backend': ev.storage_backend,
        'worm_immutable': bool(ev.worm_immutable),
        'malware_scan_status': ev.malware_scan_status,
        'malware_scanner': ev.malware_scanner,
        'legal_hold': bool(ev.legal_hold),
        'sealed': bool(ev.sealed),
        'collection_method': ev.collection_method,
        'source_url': ev.source_url,
        'collected_by_id': ev.collected_by_id,
        'collected_at': ev.created_at.isoformat(),
        'integrity_check_before_manifest': result,
        'note': 'This manifest verifies stored digest consistency; it is not by itself a PKI digital signature or proof of source authenticity.',
    }
    manifest['manifest_sha256'] = hashlib.sha256(canonical_json_bytes(manifest)).hexdigest()
    return manifest

@app.get('/api/v1/evidence/{evidence_id}/custody')
def get_custody(evidence_id: int, db: Session = Depends(get_db), user: Principal = Depends(require_authenticated)):
    ev = get_evidence(db, evidence_id, user)
    append_custody_event(db, ev, user, 'VIEWED', 'Evidence custody record accessed')
    audit(db, user, 'EVIDENCE_CUSTODY_VIEWED', 'EVIDENCE', ev.id)
    chain = custody_verification(db, ev)
    rows = db.scalars(select(CustodyEvent).where(CustodyEvent.evidence_id == ev.id).order_by(CustodyEvent.sequence_no)).all()
    return {
        'verification': chain,
        'events': [{
            'sequence': x.sequence_no, 'actor_id': x.actor_id, 'event_type': x.event_type,
            'description': x.description, 'previous_hash': x.previous_hash,
            'event_hash': x.event_hash, 'created_at': x.created_at.isoformat(),
        } for x in rows],
    }

@app.post('/api/v1/evidence/{evidence_id}/custody-events')
def add_custody_event_api(
    evidence_id: int, payload: CustodyEventCreate, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'EVIDENCE_OFFICER', 'LEGAL_REVIEWER')),
):
    ev = get_evidence(db, evidence_id, user)
    if payload.event_type in {'SEALED', 'LEGAL_HOLD', 'RELEASED', 'TRANSFERRED'} and not payload.approval_reference.strip():
        raise HTTPException(422, 'Approval/reference is required for this custody event')
    if payload.event_type == 'SEALED':
        ev.sealed = True
    elif payload.event_type == 'LEGAL_HOLD':
        ev.legal_hold = True
    elif payload.event_type == 'RELEASED':
        ev.legal_hold = False
    description = payload.description + (f' | approval_reference={payload.approval_reference}' if payload.approval_reference else '')
    append_custody_event(db, ev, user, payload.event_type, description)
    audit(db, user, 'EVIDENCE_CUSTODY_EVENT_ADDED', 'EVIDENCE', ev.id, payload.event_type)
    return {'evidence_id': ev.id, 'event_type': payload.event_type, 'sealed': ev.sealed, 'legal_hold': ev.legal_hold, 'chain': custody_verification(db, ev)}

# ------------------------- analysis with human review & evaluation -------------------------
@app.post('/api/v1/cases/{case_id}/analysis')
def analyze_content(
    case_id: int, payload: AnalysisCreate, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'INVESTIGATOR')),
):
    case = get_case(db, case_id, user)
    if payload.content_id:
        content = db.scalar(select(PublicContent).where(PublicContent.id == payload.content_id, PublicContent.case_id == case_id))
        if not content:
            raise HTTPException(404, 'Public content not found in this case')
    for eid in payload.evidence_ids:
        ev = db.scalar(select(Evidence).where(Evidence.id == eid, Evidence.case_id == case_id))
        if not ev:
            raise HTTPException(422, f'Evidence {eid} does not belong to this case')
    result = classify_content(payload.text)
    finding = AnalysisFinding(
        institution_id=case.institution_id,
        case_id=case_id,
        content_id=payload.content_id,
        classification=result['classification'],
        original_classification=result['classification'],
        confidence=result['confidence'],
        evidence_ids_json=json.dumps(payload.evidence_ids),
        contextual_factors_json=json.dumps(result.get('contextual_factors', [])),
        language_detected=result.get('language_detected', 'unknown'),
        created_by_id=user.id,
        excerpt=payload.text[:2000],
        explanation=result['explanation'],
        limitations=result['limitations'],
        rule_version=result.get('analysis_version', ANALYSIS_VERSION),
    )
    db.add(finding)
    db.commit()
    db.refresh(finding)
    audit(db, user, 'CONTENT_ANALYSIS_CREATED', 'ANALYSIS_FINDING', finding.id, finding.classification)
    return {
        'id': finding.id,
        **result,
        'evidence_ids': payload.evidence_ids,
        'created_at': finding.created_at.isoformat(),
        'reviewer_status': finding.reviewer_status,
        'notice': 'Advisory triage only. Human review is required; no identity or legal conclusion is inferred.',
    }

@app.get('/api/v1/cases/{case_id}/analysis')
def list_analysis(case_id: int, db: Session = Depends(get_db), user: Principal = Depends(require_authenticated)):
    get_case(db, case_id, user)
    rows = db.scalars(select(AnalysisFinding).where(AnalysisFinding.case_id == case_id).order_by(AnalysisFinding.created_at.desc())).all()
    return [
        {'id': x.id, 'case_id': x.case_id, 'classification': x.classification,
         'original_classification': x.original_classification, 'confidence': x.confidence,
         'evidence_ids': json.loads(x.evidence_ids_json or '[]'),
         'contextual_factors': json.loads(x.contextual_factors_json or '[]'),
         'language_detected': x.language_detected, 'rule_version': x.rule_version,
         'reviewer_status': x.reviewer_status, 'explanation': x.explanation,
         'limitations': x.limitations, 'reviewer_notes': x.reviewer_notes,
         'excerpt': x.excerpt, 'created_at': x.created_at.isoformat()}
        for x in rows
    ]

@app.patch('/api/v1/analysis/{finding_id}/review')
def review_analysis(
    finding_id: int, payload: AnalysisReview, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'LEGAL_REVIEWER')),
):
    q = select(AnalysisFinding).where(AnalysisFinding.id == finding_id)
    if not is_root(user):
        q = q.where(AnalysisFinding.institution_id == user.institution_id)
    finding = db.scalar(q)
    if not finding:
        raise HTTPException(404, 'Finding not found')
    get_case(db, finding.case_id, user)
    if finding.created_by_id == user.id:
        raise HTTPException(403, 'Separation of duties: analysis creator cannot review the same finding')
    if not finding.original_classification:
        finding.original_classification = finding.classification
    if payload.reviewer_status == 'CORRECTED':
        if not payload.corrected_classification:
            raise HTTPException(422, 'Corrected classification is required')
        finding.classification = payload.corrected_classification
    finding.reviewer_status = payload.reviewer_status
    finding.reviewer_notes = payload.notes
    finding.reviewed_by_id = user.id
    finding.reviewed_at = utcnow()
    db.commit()
    audit(db, user, 'ANALYSIS_HUMAN_REVIEWED', 'ANALYSIS_FINDING', finding.id, payload.reviewer_status)
    return {
        'id': finding.id, 'original_classification': finding.original_classification,
        'classification': finding.classification, 'reviewer_status': finding.reviewer_status,
    }

@app.get('/api/v1/analysis/metrics')
def analysis_evaluation_metrics(
    db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'LEGAL_REVIEWER', 'AUDITOR')),
):
    q = select(AnalysisFinding)
    if not is_root(user):
        q = q.where(AnalysisFinding.institution_id == user.institution_id)
    rows = db.scalars(q).all()
    reviewed = [r for r in rows if r.reviewer_status != 'PENDING']
    disagreements = [
        r for r in reviewed
        if r.reviewer_status in {'CORRECTED', 'DISMISSED'}
        or (r.original_classification and r.original_classification != r.classification)
    ]
    false_positives = [
        r for r in reviewed
        if (r.original_classification or r.classification) not in {'NEEDS_HUMAN_REVIEW', 'NO_VIOLATION_ESTABLISHED'}
        and (r.reviewer_status == 'DISMISSED' or r.classification == 'NO_VIOLATION_ESTABLISHED')
    ]
    false_negatives = [
        r for r in reviewed
        if (r.original_classification or '') in {'NEEDS_HUMAN_REVIEW', 'NO_VIOLATION_ESTABLISHED'}
        and r.reviewer_status == 'CORRECTED'
        and r.classification not in {'NEEDS_HUMAN_REVIEW', 'NO_VIOLATION_ESTABLISHED'}
    ]
    rev_count = len(reviewed)
    return {
        'total_findings': len(rows),
        'reviewed_findings': rev_count,
        'pending_findings': len(rows) - rev_count,
        'reviewer_disagreements': len(disagreements),
        'disagreement_rate': round(len(disagreements) / rev_count, 4) if rev_count else 0.0,
        'false_positives': len(false_positives),
        'false_positive_rate': round(len(false_positives) / rev_count, 4) if rev_count else 0.0,
        'false_negatives': len(false_negatives),
        'false_negative_rate': round(len(false_negatives) / rev_count, 4) if rev_count else 0.0,
    }

@app.post('/api/v1/analysis/benchmark')
def execute_analysis_benchmark(
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'AUDITOR')),
):
    return run_synthetic_benchmark()

# ------------------------- platform reports and escalation -------------------------
@app.post('/api/v1/cases/{case_id}/platform-reports')
def create_platform_report(
    case_id: int, payload: ReportCreate, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'PLATFORM_REPORT_OFFICER')),
):
    case = get_case(db, case_id, user)
    adapter = get_platform_adapter(payload.platform)
    row = PlatformReport(
        institution_id=case.institution_id, case_id=case_id, created_by_id=user.id,
        submission_method=adapter.info().submission_mode, **payload.model_dump(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    audit(db, user, 'PLATFORM_REPORT_DRAFTED', 'PLATFORM_REPORT', row.id, row.platform)
    return {'id': row.id, 'status': row.status, 'submission_method': row.submission_method}

@app.get('/api/v1/cases/{case_id}/platform-reports')
def list_platform_reports(case_id: int, db: Session = Depends(get_db), user: Principal = Depends(require_authenticated)):
    get_case(db, case_id, user)
    rows = db.scalars(select(PlatformReport).where(PlatformReport.case_id == case_id)).all()
    return [
        {'id': x.id, 'case_id': x.case_id, 'platform': x.platform, 'category': x.report_category,
         'status': x.status, 'submission_method': x.submission_method,
         'official_reference': x.official_reference, 'response_notes': x.response_notes,
         'outcome_verified': x.outcome_verified, 'response_evidence_id': x.response_evidence_id,
         'submitted_at': x.submitted_at.isoformat() if x.submitted_at else None,
         'no_response_deadline_at': x.no_response_deadline_at.isoformat() if x.no_response_deadline_at else None}
        for x in rows
    ]

@app.post('/api/v1/platform-reports/{report_id}/prepare-package')
def prepare_platform_submission_package(
    report_id: int, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'PLATFORM_REPORT_OFFICER')),
):
    q = select(PlatformReport).where(PlatformReport.id == report_id)
    if not is_root(user):
        q = q.where(PlatformReport.institution_id == user.institution_id)
    row = db.scalar(q)
    if not row:
        raise HTTPException(404, 'Platform report not found')
    get_case(db, row.case_id, user)
    evidences = db.scalars(select(Evidence).where(Evidence.case_id == row.case_id)).all()
    ev_hashes = [{'evidence_id': str(e.id), 'filename': e.original_filename, 'sha256': e.sha256} for e in evidences]
    adapter = get_platform_adapter(row.platform)
    pkg = adapter.prepare_submission_package({
        'id': row.id, 'case_id': row.case_id, 'report_category': row.report_category,
        'policy_category': row.policy_category, 'account_url': row.account_url, 'content_url': row.content_url,
    }, ev_hashes)
    audit(db, user, 'PLATFORM_REPORT_PACKAGE_PREPARED', 'PLATFORM_REPORT', row.id, row.platform)
    return pkg

@app.get('/api/v1/platform-reports/no-response')
def no_response_platform_reports(
    db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'PLATFORM_REPORT_OFFICER', 'AUDITOR')),
):
    now = utcnow()
    q = select(PlatformReport).where(
        PlatformReport.status.in_(['SUBMITTED', 'UNDER_REVIEW', 'APPEAL_SUBMITTED']),
        PlatformReport.no_response_deadline_at.is_not(None),
        PlatformReport.no_response_deadline_at <= now,
    )
    if not is_root(user):
        q = q.where(PlatformReport.institution_id == user.institution_id)
    rows = db.scalars(q.order_by(PlatformReport.no_response_deadline_at.asc())).all()
    return {
        'items': [{
            'id': r.id, 'case_id': r.case_id, 'platform': r.platform, 'status': r.status,
            'official_reference': r.official_reference,
            'no_response_deadline_at': r.no_response_deadline_at.isoformat() if r.no_response_deadline_at else None,
        } for r in rows],
        'count': len(rows),
    }

@app.patch('/api/v1/platform-reports/{report_id}')
def update_platform_report(
    report_id: int, payload: PlatformReportUpdate, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'PLATFORM_REPORT_OFFICER')),
):
    q = select(PlatformReport).where(PlatformReport.id == report_id)
    if not is_root(user):
        q = q.where(PlatformReport.institution_id == user.institution_id)
    row = db.scalar(q)
    if not row:
        raise HTTPException(404, 'Platform report not found')
    get_case(db, row.case_id, user)
    transitions = {
        'DRAFT': {'READY_FOR_REVIEW'},
        'READY_FOR_REVIEW': {'APPROVED', 'REJECTED'},
        'APPROVED': {'SUBMITTED'},
        'SUBMITTED': {'UNDER_REVIEW', 'NO_RESPONSE', 'ESCALATED', 'REJECTED', 'NO_ACTION'},
        'UNDER_REVIEW': {'NO_RESPONSE', 'ESCALATED', 'REJECTED', 'CONTENT_REMOVED', 'ACCOUNT_RESTRICTED', 'ACCOUNT_DISABLED', 'NO_ACTION'},
        'NO_RESPONSE': {'ESCALATED', 'SUBMITTED', 'CLOSED'},
        'REJECTED': {'APPEAL_SUBMITTED', 'CLOSED'},
        'APPEAL_SUBMITTED': {'UNDER_REVIEW', 'NO_RESPONSE', 'ESCALATED', 'CONTENT_REMOVED', 'ACCOUNT_RESTRICTED', 'ACCOUNT_DISABLED', 'NO_ACTION'},
        'ESCALATED': {'UNDER_REVIEW', 'NO_RESPONSE', 'REJECTED', 'CONTENT_REMOVED', 'ACCOUNT_RESTRICTED', 'ACCOUNT_DISABLED', 'NO_ACTION'},
        'CONTENT_REMOVED': {'CLOSED'}, 'ACCOUNT_RESTRICTED': {'CLOSED'},
        'ACCOUNT_DISABLED': {'CLOSED'}, 'NO_ACTION': {'APPEAL_SUBMITTED', 'CLOSED'},
        'CLOSED': set(),
    }
    if payload.status not in transitions.get(row.status, set()):
        raise HTTPException(409, f'Invalid platform report transition: {row.status} -> {payload.status}')
    outcome_states = {'CONTENT_REMOVED', 'ACCOUNT_RESTRICTED', 'ACCOUNT_DISABLED'}
    if payload.status in outcome_states:
        if not payload.outcome_verified or len(payload.response_notes.strip()) < 10 or not payload.response_evidence_id:
            raise HTTPException(422, 'Verified outcome requires response notes and evidence reference')
        response_evidence = db.scalar(select(Evidence).where(
            Evidence.id == payload.response_evidence_id,
            Evidence.case_id == row.case_id,
            Evidence.institution_id == row.institution_id,
        ))
        if not response_evidence:
            raise HTTPException(422, 'Response evidence must belong to the same case')
        if response_evidence.collection_method not in {'OFFICIAL_API', 'AUTHORIZED_EXPORT'}:
            raise HTTPException(422, 'A user-submitted screenshot cannot independently verify a platform enforcement outcome')
        verified_response = custody_verification(db, response_evidence)
        if not verified_response['file_sha256_valid'] or not verified_response['custody_chain_valid']:
            raise HTTPException(409, 'Platform response evidence integrity is not verified')
    if payload.status == 'SUBMITTED' and row.status != 'APPROVED':
        raise HTTPException(409, 'Report must be independently approved before submission')
    if payload.status == 'APPROVED':
        if row.status != 'READY_FOR_REVIEW':
            raise HTTPException(409, 'Report must be marked READY_FOR_REVIEW first')
        if user.id == row.created_by_id:
            raise HTTPException(403, 'Separation of duties: report creator cannot approve the same report')
        row.approved_by_id = user.id
    if payload.status == 'SUBMITTED':
        now = utcnow()
        row.submitted_at = now
        row.no_response_deadline_at = now + timedelta(hours=config.DEFAULT_NO_RESPONSE_SLA_HOURS)
    row.status = payload.status
    if payload.official_reference.strip():
        row.official_reference = payload.official_reference.strip()
    if payload.response_notes.strip():
        row.response_notes = payload.response_notes.strip()
    if payload.status in outcome_states:
        row.outcome_verified = True
    elif payload.status == 'CLOSED':
        # Preserve prior outcome_verified state when closing; disallow fabricating verification on closure
        if payload.outcome_verified and not row.outcome_verified:
            raise HTTPException(422, 'Cannot assert outcome_verified on CLOSED without a prior verified enforcement outcome')
    else:
        if payload.outcome_verified:
            raise HTTPException(422, 'outcome_verified may only be set on verified enforcement outcome states')
        row.outcome_verified = False
    if payload.response_evidence_id is not None:
        row.response_evidence_id = payload.response_evidence_id
    row.updated_at = utcnow()
    db.commit()
    audit(db, user, 'PLATFORM_REPORT_STATUS_CHANGED', 'PLATFORM_REPORT', row.id, f'{payload.status}:{row.official_reference}')
    return {
        'id': row.id, 'status': row.status, 'official_reference': row.official_reference,
        'response_notes': row.response_notes, 'outcome_verified': row.outcome_verified,
    }

@app.get('/api/v1/platform-reports/{report_id}/history')
def platform_report_history(
    report_id: int, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'PLATFORM_REPORT_OFFICER', 'LEGAL_REVIEWER', 'AUDITOR')),
):
    q = select(PlatformReport).where(PlatformReport.id == report_id)
    if not is_root(user):
        q = q.where(PlatformReport.institution_id == user.institution_id)
    row = db.scalar(q)
    if not row:
        raise HTTPException(404, 'Platform report not found')
    get_case(db, row.case_id, user)
    events = db.scalars(
        select(AuditEvent).where(
            AuditEvent.institution_id == row.institution_id,
            AuditEvent.object_type == 'PLATFORM_REPORT',
            AuditEvent.object_id == str(row.id),
        ).order_by(AuditEvent.created_at.asc())
    ).all()
    return {
        'report_id': row.id,
        'platform': row.platform,
        'current_status': row.status,
        'official_reference': row.official_reference,
        'items': [{
            'id': e.id, 'actor_id': e.actor_id, 'action': e.action,
            'details': e.details, 'created_at': e.created_at.isoformat(),
        } for e in events],
    }

@app.post('/api/v1/cases/{case_id}/escalations')
def create_escalation(
    case_id: int, payload: EscalationCreate, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'LEGAL_REVIEWER', 'PLATFORM_REPORT_OFFICER')),
):
    case = get_case(db, case_id, user)
    if payload.platform_report_id:
        report = db.scalar(select(PlatformReport).where(
            PlatformReport.id == payload.platform_report_id,
            PlatformReport.case_id == case_id,
            PlatformReport.institution_id == case.institution_id,
        ))
        if not report:
            raise HTTPException(404, 'Linked platform report not found')
    next_fup = parse_iso(payload.next_followup_at) or (utcnow() + timedelta(hours=payload.followup_interval_hours))
    item = Escalation(
        institution_id=case.institution_id, case_id=case_id,
        platform_report_id=payload.platform_report_id, destination=payload.destination,
        reason=payload.reason, followup_interval_hours=payload.followup_interval_hours,
        next_followup_at=next_fup, created_by_id=user.id,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    audit(db, user, 'ESCALATION_CREATED', 'ESCALATION', item.id)
    return {'id': item.id, 'status': item.status, 'next_followup_at': item.next_followup_at.isoformat() if item.next_followup_at else None}

@app.get('/api/v1/cases/{case_id}/escalations')
def list_escalations(case_id: int, db: Session = Depends(get_db), user: Principal = Depends(require_authenticated)):
    get_case(db, case_id, user)
    rows = db.scalars(select(Escalation).where(Escalation.case_id == case_id).order_by(Escalation.created_at.desc())).all()
    return [
        {'id': x.id, 'case_id': x.case_id, 'destination': x.destination, 'reason': x.reason,
         'status': x.status, 'reference_number': x.reference_number,
         'followup_interval_hours': x.followup_interval_hours,
         'next_followup_at': x.next_followup_at.isoformat() if x.next_followup_at else None,
         'created_at': x.created_at.isoformat()}
        for x in rows
    ]

@app.patch('/api/v1/escalations/{escalation_id}')
def update_escalation(
    escalation_id: int, payload: EscalationUpdate, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'LEGAL_REVIEWER', 'PLATFORM_REPORT_OFFICER')),
):
    q = select(Escalation).where(Escalation.id == escalation_id)
    if not is_root(user):
        q = q.where(Escalation.institution_id == user.institution_id)
    item = db.scalar(q)
    if not item:
        raise HTTPException(404, 'Escalation not found')
    get_case(db, item.case_id, user)
    item.status = payload.status
    if payload.reference_number.strip():
        item.reference_number = payload.reference_number.strip()
    if payload.next_followup_at is not None:
        item.next_followup_at = parse_iso(payload.next_followup_at)
    db.commit()
    audit(db, user, 'ESCALATION_UPDATED', 'ESCALATION', item.id, payload.status + ':' + payload.notes)
    return {'id': item.id, 'status': item.status}

# ------------------------- legal / attribution request control -------------------------
@app.post('/api/v1/cases/{case_id}/legal-requests')
def create_legal_request(
    case_id: int, payload: LegalRequestCreate, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'LEGAL_REVIEWER')),
):
    case = get_case(db, case_id, user)
    for eid in payload.evidence_ids:
        ev = db.scalar(select(Evidence).where(Evidence.id == eid, Evidence.case_id == case_id))
        if not ev:
            raise HTTPException(422, f'Evidence {eid} does not belong to this case')
    item = LegalRequest(
        institution_id=case.institution_id, case_id=case_id, created_by_id=user.id,
        request_type=payload.request_type, account_identifier=payload.account_identifier,
        legal_basis=payload.legal_basis, requesting_authority=payload.requesting_authority,
        destination=payload.destination, requested_categories=payload.requested_categories,
        court_order_reference=payload.court_order_reference,
        international_coop_ref=payload.international_coop_ref,
        evidence_ids_json=json.dumps(payload.evidence_ids),
        followup_interval_hours=payload.followup_interval_hours,
        next_followup_at=utcnow() + timedelta(hours=payload.followup_interval_hours),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    audit(db, user, 'LEGAL_ATTRIBUTION_REQUEST_DRAFTED', 'LEGAL_REQUEST', item.id)
    return {'id': item.id, 'status': item.status, 'note': 'Draft only; no request was sent to any platform or authority.'}

@app.post('/api/v1/legal-requests/{request_id}/decision')
def decide_legal_request(
    request_id: int, payload: LegalRequestDecision, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'LEGAL_REVIEWER')),
):
    q = select(LegalRequest).where(LegalRequest.id == request_id)
    if not is_root(user):
        q = q.where(LegalRequest.institution_id == user.institution_id)
    item = db.scalar(q)
    if not item:
        raise HTTPException(404, 'Legal request not found')
    get_case(db, item.case_id, user)
    if item.created_by_id == user.id:
        raise HTTPException(403, 'Separation of duties: creator cannot approve own legal request')
    item.status = payload.decision
    item.approval_authority = payload.approval_authority
    item.approved_by_id = user.id
    db.commit()
    audit(db, user, 'LEGAL_REQUEST_DECISION', 'LEGAL_REQUEST', item.id, payload.decision + ':' + payload.notes)
    return {'id': item.id, 'status': item.status}

@app.patch('/api/v1/legal-requests/{request_id}')
def update_legal_request(
    request_id: int, payload: LegalRequestStatusUpdate, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'LEGAL_REVIEWER')),
):
    q = select(LegalRequest).where(LegalRequest.id == request_id)
    if not is_root(user):
        q = q.where(LegalRequest.institution_id == user.institution_id)
    item = db.scalar(q)
    if not item:
        raise HTTPException(404, 'Legal request not found')
    get_case(db, item.case_id, user)
    allowed_transitions = {
        'APPROVED': {'SUBMITTED'},
        'REJECTED': {'CLOSED'},
        'SUBMITTED': {'ACKNOWLEDGED', 'RESPONSE_RECEIVED', 'UNDER_LEGAL_REVIEW', 'CLOSED'},
        'ACKNOWLEDGED': {'RESPONSE_RECEIVED', 'UNDER_LEGAL_REVIEW', 'CLOSED'},
        'RESPONSE_RECEIVED': {'UNDER_LEGAL_REVIEW', 'CLOSED'},
        'UNDER_LEGAL_REVIEW': {'RESPONSE_RECEIVED', 'CLOSED'},
        'CLOSED': set(),
    }
    if payload.status not in allowed_transitions.get(item.status, set()):
        raise HTTPException(409, f'Invalid legal request transition: {item.status} -> {payload.status}')
    if payload.status == 'SUBMITTED' and not payload.reference_number.strip():
        raise HTTPException(422, 'An official submission reference is required')
    if payload.status == 'ACKNOWLEDGED' and not payload.reference_number.strip():
        raise HTTPException(422, 'An acknowledgment reference is required')
    if payload.status == 'RESPONSE_RECEIVED':
        if not payload.response_evidence_id or len(payload.response_notes.strip()) < 10:
            raise HTTPException(422, 'A received response requires notes and an evidence record')
        response_evidence = db.scalar(select(Evidence).where(
            Evidence.id == payload.response_evidence_id,
            Evidence.case_id == item.case_id,
            Evidence.institution_id == item.institution_id,
        ))
        if not response_evidence:
            raise HTTPException(422, 'Response evidence must belong to the same case and institution')
        integrity = custody_verification(db, response_evidence)
        if not integrity['file_sha256_valid'] or not integrity['custody_chain_valid']:
            raise HTTPException(409, 'Response evidence integrity verification failed')
        if payload.response_classification == 'NOT_RECEIVED':
            raise HTTPException(422, 'Set the response data classification when a response is received')
    item.status = payload.status
    if payload.reference_number.strip():
        item.reference_number = payload.reference_number.strip()
    if payload.response_classification != 'NOT_RECEIVED' or item.response_classification == 'NOT_RECEIVED':
        item.response_classification = payload.response_classification
    if payload.response_notes.strip():
        item.response_notes = payload.response_notes.strip()
    if payload.response_evidence_id is not None:
        item.response_evidence_id = payload.response_evidence_id
    if payload.retention_deadline is not None:
        item.retention_deadline = parse_iso(payload.retention_deadline)
    db.commit()
    audit(db, user, 'LEGAL_REQUEST_STATUS_CHANGED', 'LEGAL_REQUEST', item.id, payload.status)
    return {
        'id': item.id, 'status': item.status, 'reference_number': item.reference_number,
        'response_classification': item.response_classification, 'response_evidence_id': item.response_evidence_id,
    }

@app.get('/api/v1/cases/{case_id}/legal-requests')
def list_legal_requests(
    case_id: int, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'LEGAL_REVIEWER', 'AUDITOR')),
):
    get_case(db, case_id, user)
    rows = db.scalars(select(LegalRequest).where(LegalRequest.case_id == case_id)).all()
    can_view_response_details = user.role in {'ROOT_OWNER', 'SECURITY_DIRECTOR', 'LEGAL_REVIEWER', 'AUDITOR'}
    return [{
        'id': x.id, 'case_id': x.case_id, 'request_type': x.request_type,
        'account_identifier': x.account_identifier, 'legal_basis': x.legal_basis,
        'requesting_authority': x.requesting_authority, 'destination': x.destination,
        'court_order_reference': x.court_order_reference, 'international_coop_ref': x.international_coop_ref,
        'evidence_ids': json.loads(x.evidence_ids_json or '[]'),
        'status': x.status, 'reference_number': x.reference_number,
        'response_classification': x.response_classification if can_view_response_details else 'RESTRICTED',
        'response_evidence_id': x.response_evidence_id if can_view_response_details else None,
        'response_notes': x.response_notes if can_view_response_details else 'Restricted to authorized legal/security reviewers',
        'retention_deadline': x.retention_deadline.isoformat() if x.retention_deadline else None,
        'created_at': x.created_at.isoformat(),
    } for x in rows]

@app.get('/api/v1/legal-requests/retention-due')
def legal_retention_due(
    within_days: int = Query(30, ge=0, le=365),
    db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'LEGAL_REVIEWER', 'AUDITOR')),
):
    cutoff = utcnow() + timedelta(days=within_days)
    q = select(LegalRequest).where(LegalRequest.retention_deadline.is_not(None), LegalRequest.retention_deadline <= cutoff)
    if not is_root(user):
        q = q.where(LegalRequest.institution_id == user.institution_id)
    rows = db.scalars(q.order_by(LegalRequest.retention_deadline.asc())).all()
    return {'items': [
        {'id': r.id, 'case_id': r.case_id, 'request_type': r.request_type, 'status': r.status,
         'retention_deadline': r.retention_deadline.isoformat() if r.retention_deadline else None}
        for r in rows
    ], 'count': len(rows)}

@app.get('/api/v1/escalations/due')
def due_escalations(db: Session = Depends(get_db), user: Principal = Depends(require_authenticated)):
    now = utcnow()
    q = select(Escalation).where(
        Escalation.next_followup_at.is_not(None),
        Escalation.next_followup_at <= now,
        Escalation.status.notin_(['RESOLVED', 'CLOSED']),
    )
    if not is_root(user):
        q = q.where(Escalation.institution_id == user.institution_id)
    rows = db.scalars(q.order_by(Escalation.next_followup_at.asc()).limit(100)).all()
    visible = []
    for row in rows:
        try:
            get_case(db, row.case_id, user)
        except HTTPException:
            continue
        visible.append({
            'id': row.id, 'case_id': row.case_id, 'destination': row.destination,
            'status': row.status, 'next_followup_at': row.next_followup_at.isoformat(),
            'reference_number': row.reference_number,
        })
    return {
        'items': visible, 'count': len(visible), 'scheduled_notifications': False,
        'note': 'This endpoint lists due follow-ups; external email/SMS notification delivery requires configuring an authorized mail/SMS relay.',
    }

@app.get('/api/v1/cases/{case_id}/timeline')
def case_timeline(case_id: int, db: Session = Depends(get_db), user: Principal = Depends(require_authenticated)):
    case = get_case(db, case_id, user)
    return {'case_id': case_id, 'items': _build_case_timeline_items(db, case)}

@app.get('/api/v1/cases/{case_id}/correlations')
def case_correlations(case_id: int, db: Session = Depends(get_db), user: Principal = Depends(require_authenticated)):
    case = get_case(db, case_id, user)
    return correlation.detect_case_correlations(db, case, user)

# ------------------------- investigation reports and audit -------------------------
@app.get('/api/v1/cases/{case_id}/report')
def export_case_report(
    case_id: int,
    format: str = Query('json', pattern='^(json|html|pdf)$'),
    db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'LEGAL_REVIEWER', 'AUDITOR')),
):
    case = get_case(db, case_id, user)
    payload = report_payload(db, case)
    audit(db, user, 'CASE_REPORT_EXPORTED', 'CASE', case.id, format)
    filename = f'{case.reference}-investigation-report'
    if format == 'json':
        body = json.dumps(payload, ensure_ascii=False, indent=2).encode('utf-8')
        return Response(body, media_type='application/json', headers={'Content-Disposition': f'attachment; filename="{filename}.json"'})
    if format == 'html':
        def esc(v):
            return html.escape(str(v))
        sections = []
        for title, key in [
            ('Institution', 'institution'), ('Case', 'case'), ('Incident Summary', 'incident_summary'),
            ('Investigation Notes', 'investigation_notes'), ('Accounts', 'accounts'),
            ('Public Content', 'public_content'), ('Evidence & Custody', 'evidence'),
            ('Analysis Findings & Human Review', 'analysis_findings'),
            ('Unverified Findings', 'unverified_findings'), ('Correlations', 'correlations'),
            ('Platform Reports & Responses', 'platform_reports'),
            ('Legal & Attribution Requests', 'legal_request_references'),
            ('Escalations', 'escalations'), ('Investigation Timeline', 'investigation_timeline'),
            ('Limitations', 'limitations'), ('Final Assessment', 'final_assessment'),
        ]:
            sections.append(f'<h2>{esc(title)}</h2><pre dir="auto">{esc(json.dumps(payload.get(key), ensure_ascii=False, indent=2))}</pre>')
        body = (
            f'<!doctype html><html lang="en"><meta charset="utf-8"><title>{esc(filename)}</title>'
            f'<style>body{{font:14px Arial,sans-serif;margin:40px;color:#1d2939}}pre{{white-space:pre-wrap;background:#f3f5f8;padding:16px;border-radius:6px}}h1,h2{{color:#163a5f}}.notice{{background:#fff8e6;border:1px solid #d4a72c;padding:12px;border-radius:6px}}</style>'
            f'<h1>Digital Investigation Report — {esc(case.reference)}</h1>'
            f'<p><strong>Report Integrity SHA-256:</strong> <code>{esc(payload["report_integrity_hash"])}</code></p>'
            f'<p class="notice">Note: A report hash verifies byte integrity only and does not by itself establish legal authenticity.</p>'
            f'{"".join(sections)}</html>'
        )
        return HTMLResponse(body, headers={'Content-Disposition': f'attachment; filename="{filename}.html"'})

    sections_html = []
    for title, key in [
        ('المؤسسة', 'institution'), ('بيانات القضية', 'case'), ('ملخص الحادثة', 'incident_summary'),
        ('ملاحظات التحقيق', 'investigation_notes'), ('الحسابات', 'accounts'), ('المحتوى العام', 'public_content'),
        ('الأدلة وسلسلة الحيازة', 'evidence'), ('نتائج التحليل والمراجعة البشرية', 'analysis_findings'),
        ('النتائج غير المتحققة', 'unverified_findings'), ('الارتباطات', 'correlations'),
        ('بلاغات المنصات والردود', 'platform_reports'), ('الطلبات القانونية والإسناد', 'legal_request_references'),
        ('التصعيد', 'escalations'), ('الخط الزمني', 'investigation_timeline'),
    ]:
        sections_html.append(f'<h2>{html.escape(title)}</h2><pre dir="auto">{html.escape(json.dumps(payload.get(key), ensure_ascii=False, indent=2))}</pre>')
    html_doc = f'''<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><style>
    @page {{ size:A4; margin:18mm }} body {{ font-family:"Noto Sans Arabic",sans-serif; color:#172435; font-size:10pt }}
    h1 {{ color:#124e55 }} h2 {{ margin-top:20px; border-bottom:1px solid #9db0bd; padding-bottom:5px }}
    pre {{ white-space:pre-wrap; overflow-wrap:anywhere; background:#f2f5f7; padding:10px; font-family:monospace; direction:auto }}
    .hash {{ direction:ltr; unicode-bidi:embed; overflow-wrap:anywhere }}
    </style></head><body><h1>تقرير التحقيق الرقمي</h1><p>رقم القضية: {html.escape(case.reference)}</p>
    <p>بصمة التقرير SHA-256: <span class="hash">{html.escape(payload['report_integrity_hash'])}</span></p>
    {''.join(sections_html)}<h2>القيود</h2><ul>{''.join(f'<li>{html.escape(x)}</li>' for x in payload['limitations'])}</ul>
    <h2>التقييم النهائي</h2><p>{html.escape(payload['final_assessment'])}</p></body></html>'''
    try:
        from weasyprint import HTML  # type: ignore
        pdf_bytes = HTML(string=html_doc, base_url=os.getcwd()).write_pdf()
        return Response(pdf_bytes, media_type='application/pdf', headers={'Content-Disposition': f'attachment; filename="{filename}.pdf"'})
    except Exception:
        buff = BytesIO()
        pdf = canvas.Canvas(buff, pagesize=A4)
        _, height = A4
        y = height - 50
        pdf.setTitle(filename)
        pdf.setFont('Helvetica-Bold', 15)
        pdf.drawString(42, y, f'Digital Investigation Report - {case.reference}')
        y -= 26
        pdf.setFont('Helvetica', 9)
        lines = [
            f'Institution: {payload["institution"]["name"] if payload["institution"] else "N/A"}',
            f'Case: {case.reference} | {case.title}',
            f'Category: {case.category} | Severity: {case.severity} | Status: {case.status}',
            f'Accounts: {len(payload["accounts"])} | Public Content: {len(payload["public_content"])}',
            f'Evidence items: {len(payload["evidence"])} | Analysis findings: {len(payload["analysis_findings"])} (Unverified: {len(payload["unverified_findings"])})',
            f'Platform reports: {len(payload["platform_reports"])} | Legal requests: {len(payload["legal_request_references"])}',
            f'Correlations: {len(payload["correlations"])} | Timeline events: {len(payload["investigation_timeline"])}',
            f'Report SHA-256: {payload["report_integrity_hash"]}',
            'Notice: A report hash verifies byte integrity only; it does not establish legal authenticity.',
            'Final Assessment: ' + payload['final_assessment'],
        ]
        for line in lines:
            if y < 60:
                pdf.showPage()
                y = height - 50
                pdf.setFont('Helvetica', 9)
            pdf.drawString(42, y, str(line)[:115])
            y -= 16
        pdf.save()
        buff.seek(0)
        return Response(buff.getvalue(), media_type='application/pdf', headers={'Content-Disposition': f'attachment; filename="{filename}.pdf"'})

@app.get('/api/v1/reports/verify')
def verify_report(
    case_id: int, db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'LEGAL_REVIEWER', 'AUDITOR')),
):
    case = get_case(db, case_id, user)
    payload = report_payload(db, case)
    reported = payload.pop('report_integrity_hash')
    payload['report_metadata'].pop('generated_at', None)
    recalculated = hashlib.sha256(canonical_json_bytes(payload)).hexdigest()
    valid = secrets.compare_digest(reported, recalculated)
    audit(db, user, 'CASE_REPORT_INTEGRITY_VERIFIED', 'CASE', case.id, 'PASS' if valid else 'FAIL')
    return {'case_id': case_id, 'integrity_valid': valid, 'sha256': reported, 'method': 'canonical-json-v1'}

@app.post('/api/v1/reports/verify-payload')
def verify_uploaded_report_payload(
    body: ReportVerifyPayload,
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'LEGAL_REVIEWER', 'AUDITOR')),
):
    data = json.loads(json.dumps(body.report))
    reported = str(data.pop('report_integrity_hash', ''))
    if not reported:
        raise HTTPException(422, 'Missing report_integrity_hash in report payload')
    if isinstance(data.get('report_metadata'), dict):
        data['report_metadata'].pop('generated_at', None)
    recalculated = hashlib.sha256(canonical_json_bytes(data)).hexdigest()
    valid = secrets.compare_digest(reported, recalculated)
    return {
        'integrity_valid': valid,
        'reported_sha256': reported,
        'recalculated_sha256': recalculated,
        'note': 'Hash verification checks canonical byte integrity only; it does not establish legal authenticity.',
    }

@app.get('/api/v1/audit-logs')
def list_audit_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    action: str | None = None,
    object_type: str | None = None,
    db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'AUDITOR')),
):
    q = select(AuditEvent)
    if not is_root(user):
        q = q.where(AuditEvent.institution_id == user.institution_id)
    if action:
        q = q.where(AuditEvent.action.ilike(f'%{action.strip()}%'))
    if object_type:
        q = q.where(AuditEvent.object_type == object_type)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.scalars(q.order_by(AuditEvent.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return {
        'items': [{
            'id': x.id, 'institution_id': x.institution_id, 'actor_id': x.actor_id,
            'action': x.action, 'object_type': x.object_type, 'object_id': x.object_id,
            'details': x.details, 'created_at': x.created_at.isoformat(),
        } for x in rows],
        'page': page, 'page_size': page_size, 'total': total,
    }

@app.get('/api/v1/dashboard/summary')
def dashboard_summary(db: Session = Depends(get_db), user: Principal = Depends(require_authenticated)):
    visible_cases_subq = visible_cases_query(select(Case.id), user)
    visible_ids = list(db.scalars(visible_cases_subq).all())
    if is_root(user):
        cq = select(func.count()).select_from(Case)
        eq = select(func.count()).select_from(Evidence)
        pq = select(func.count()).select_from(PlatformReport)
        lq = select(func.count()).select_from(LegalRequest)
        aq = select(func.count()).select_from(AnalysisFinding).where(AnalysisFinding.reviewer_status == 'PENDING')
        corr_q = select(func.count()).select_from(IntelligenceCorrelation)
    elif user.role in {'INVESTIGATOR', 'EVIDENCE_OFFICER', 'LEGAL_REVIEWER'}:
        if not visible_ids:
            return {
                'cases': 0, 'evidence_items': 0, 'platform_reports': 0,
                'legal_requests': 0, 'pending_reviews': 0, 'correlations': 0,
                'generated_from_database': True,
            }
        cq = select(func.count()).select_from(Case).where(Case.id.in_(visible_ids))
        eq = select(func.count()).select_from(Evidence).where(Evidence.case_id.in_(visible_ids))
        pq = select(func.count()).select_from(PlatformReport).where(PlatformReport.case_id.in_(visible_ids))
        lq = select(func.count()).select_from(LegalRequest).where(LegalRequest.case_id.in_(visible_ids))
        aq = select(func.count()).select_from(AnalysisFinding).where(AnalysisFinding.case_id.in_(visible_ids), AnalysisFinding.reviewer_status == 'PENDING')
        corr_q = select(func.count()).select_from(IntelligenceCorrelation).where(IntelligenceCorrelation.source_case_id.in_(visible_ids))
    else:
        cq = select(func.count()).select_from(Case).where(Case.institution_id == user.institution_id)
        eq = select(func.count()).select_from(Evidence).where(Evidence.institution_id == user.institution_id)
        pq = select(func.count()).select_from(PlatformReport).where(PlatformReport.institution_id == user.institution_id)
        lq = select(func.count()).select_from(LegalRequest).where(LegalRequest.institution_id == user.institution_id)
        aq = select(func.count()).select_from(AnalysisFinding).where(AnalysisFinding.institution_id == user.institution_id, AnalysisFinding.reviewer_status == 'PENDING')
        corr_q = select(func.count()).select_from(IntelligenceCorrelation).where(IntelligenceCorrelation.institution_id == user.institution_id)
    return {
        'cases': db.scalar(cq) or 0,
        'evidence_items': db.scalar(eq) or 0,
        'platform_reports': db.scalar(pq) or 0,
        'legal_requests': db.scalar(lq) or 0,
        'pending_reviews': db.scalar(aq) or 0,
        'correlations': db.scalar(corr_q) or 0,
        'generated_from_database': True,
    }
