import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///./cyber_defense.db')
EVIDENCE_STORAGE_DIR = Path(os.getenv('EVIDENCE_STORAGE_DIR', './private_evidence')).resolve()
CHECKPOINT_STORAGE_DIR = Path(os.getenv('CHECKPOINT_STORAGE_DIR', './private_checkpoints')).resolve()
BACKUP_STORAGE_DIR = Path(os.getenv('BACKUP_STORAGE_DIR', './private_backups')).resolve()

JWT_SECRET = os.getenv('JWT_SECRET', 'CHANGE-ME-IN-ENVIRONMENT')
JWT_ISSUER = os.getenv('JWT_ISSUER', 'cyber-defense-platform')
JWT_EXPIRE_MINUTES = int(os.getenv('JWT_EXPIRE_MINUTES', '30'))
REFRESH_TOKEN_EXPIRE_MINUTES = int(os.getenv('REFRESH_TOKEN_EXPIRE_MINUTES', str(7 * 24 * 60)))
REAUTH_WINDOW_SECONDS = int(os.getenv('REAUTH_WINDOW_SECONDS', '300'))

BOOTSTRAP_TOKEN = os.getenv('BOOTSTRAP_TOKEN', '')
ROOT_RECOVERY_TOKEN = os.getenv('ROOT_RECOVERY_TOKEN', '')
MFA_ENCRYPTION_KEY = os.getenv('MFA_ENCRYPTION_KEY', '')
EVIDENCE_ENCRYPTION_KEY = os.getenv('EVIDENCE_ENCRYPTION_KEY', '')
CUSTODY_HMAC_KEY = os.getenv('CUSTODY_HMAC_KEY', '')
CHECKPOINT_HMAC_KEY = os.getenv('CHECKPOINT_HMAC_KEY', '')

MAX_UPLOAD_BYTES = int(os.getenv('MAX_UPLOAD_BYTES', str(20 * 1024 * 1024)))
MAX_REPORT_ROWS = int(os.getenv('MAX_REPORT_ROWS', '5000'))
AUTO_CREATE_DB = os.getenv('AUTO_CREATE_DB', 'true').lower() == 'true'
CORS_ORIGINS = [x.strip() for x in os.getenv('CORS_ORIGINS', 'http://localhost:5173,http://localhost:8080').split(',') if x.strip()]

# Storage backend: 'local' (not WORM-immutable) or 's3_worm' (S3 Object Lock compatible)
EVIDENCE_STORAGE_BACKEND = os.getenv('EVIDENCE_STORAGE_BACKEND', 'local').lower()
S3_WORM_BUCKET = os.getenv('S3_WORM_BUCKET', '')
S3_WORM_ENDPOINT_URL = os.getenv('S3_WORM_ENDPOINT_URL', '')
S3_WORM_REGION = os.getenv('S3_WORM_REGION', 'us-east-1')
S3_WORM_RETENTION_MODE = os.getenv('S3_WORM_RETENTION_MODE', 'COMPLIANCE')
S3_WORM_RETENTION_DAYS = int(os.getenv('S3_WORM_RETENTION_DAYS', '365'))

# Malware scanning
MALWARE_SCAN_ENABLED = os.getenv('MALWARE_SCAN_ENABLED', 'true').lower() == 'true'
MALWARE_SCAN_PROVIDER = os.getenv('MALWARE_SCAN_PROVIDER', 'builtin_heuristic').lower()  # builtin_heuristic | clamd | http
CLAMD_HOST = os.getenv('CLAMD_HOST', '')
CLAMD_PORT = int(os.getenv('CLAMD_PORT', '3310'))
MALWARE_SCAN_HTTP_URL = os.getenv('MALWARE_SCAN_HTTP_URL', '')

# SSO (OIDC & SAML)
OIDC_ENABLED = os.getenv('OIDC_ENABLED', 'false').lower() == 'true'
OIDC_ISSUER = os.getenv('OIDC_ISSUER', '')
OIDC_CLIENT_ID = os.getenv('OIDC_CLIENT_ID', '')
OIDC_CLIENT_SECRET = os.getenv('OIDC_CLIENT_SECRET', '')
OIDC_REDIRECT_URI = os.getenv('OIDC_REDIRECT_URI', '')
SAML_ENABLED = os.getenv('SAML_ENABLED', 'false').lower() == 'true'
SAML_ENTITY_ID = os.getenv('SAML_ENTITY_ID', 'urn:smtii:cyber-defense-platform')
SAML_IDP_SSO_URL = os.getenv('SAML_IDP_SSO_URL', '')
SAML_IDP_CERT_SHA256 = os.getenv('SAML_IDP_CERT_SHA256', '')

# WebAuthn / FIDO2
WEBAUTHN_RP_ID = os.getenv('WEBAUTHN_RP_ID', 'localhost')
WEBAUTHN_RP_NAME = os.getenv('WEBAUTHN_RP_NAME', 'Cyber Defense Platform SMTII')
WEBAUTHN_ORIGIN = os.getenv('WEBAUTHN_ORIGIN', 'http://localhost:5173')

# Rate limiting & throttling
RATE_LIMIT_ENABLED = os.getenv('RATE_LIMIT_ENABLED', 'true').lower() == 'true'
RATE_LIMIT_REQUESTS = int(os.getenv('RATE_LIMIT_REQUESTS', '300'))
RATE_LIMIT_WINDOW_SECONDS = int(os.getenv('RATE_LIMIT_WINDOW_SECONDS', '60'))
LOGIN_THROTTLE_MAX_ATTEMPTS = int(os.getenv('LOGIN_THROTTLE_MAX_ATTEMPTS', '25'))
LOGIN_THROTTLE_WINDOW_SECONDS = int(os.getenv('LOGIN_THROTTLE_WINDOW_SECONDS', '300'))

# Operational SLA defaults (overridable via SystemConfig)
DEFAULT_FOLLOWUP_INTERVAL_HOURS = int(os.getenv('DEFAULT_FOLLOWUP_INTERVAL_HOURS', '72'))
DEFAULT_NO_RESPONSE_SLA_HOURS = int(os.getenv('DEFAULT_NO_RESPONSE_SLA_HOURS', '72'))
LOG_FORMAT = os.getenv('LOG_FORMAT', 'json').lower()

# Authorized external platform API tokens (absent by default -> manual official channel workflow)
META_API_TOKEN = os.getenv('META_API_TOKEN', '')
X_API_BEARER_TOKEN = os.getenv('X_API_BEARER_TOKEN', '')
TIKTOK_API_TOKEN = os.getenv('TIKTOK_API_TOKEN', '')
YOUTUBE_API_KEY = os.getenv('YOUTUBE_API_KEY', '')

ALLOWED_MIME_TYPES = {
    'image/png', 'image/jpeg', 'image/webp', 'application/pdf',
    'text/plain', 'text/html', 'application/json'
}
PRIVILEGED_ROLES = {
    'ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'LEGAL_REVIEWER',
    'EVIDENCE_OFFICER', 'PLATFORM_REPORT_OFFICER', 'INVESTIGATOR', 'AUDITOR'
}
ALL_ROLES = {
    'ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'INVESTIGATOR',
    'EVIDENCE_OFFICER', 'LEGAL_REVIEWER', 'PLATFORM_REPORT_OFFICER',
    'AUDITOR', 'READ_ONLY'
}

ROLE_PERMISSIONS: dict[str, list[str]] = {
    'ROOT_OWNER': [
        'institutions:manage', 'users:manage_all', 'roles:assign', 'permissions:manage',
        'cases:create', 'cases:read_all', 'cases:update', 'cases:assign', 'cases:transfer',
        'cases:close_approve', 'cases:reopen', 'evidence:upload', 'evidence:read',
        'evidence:download', 'evidence:verify', 'evidence:custody_manage',
        'analysis:create', 'analysis:review', 'platform_reports:manage', 'platform_reports:approve',
        'legal_requests:manage', 'legal_requests:approve', 'escalations:manage',
        'correlations:manage', 'correlations:review', 'reports:export', 'reports:verify',
        'audit:read_all', 'system:configure', 'system:backup', 'sso:configure', 'mfa:reset_users',
    ],
    'SECURITY_DIRECTOR': [
        'users:manage_institution', 'roles:assign', 'permissions:manage',
        'cases:create', 'cases:read_institution', 'cases:update', 'cases:assign', 'cases:transfer',
        'cases:close_approve', 'cases:reopen', 'evidence:upload', 'evidence:read',
        'evidence:download', 'evidence:verify', 'evidence:custody_manage',
        'analysis:create', 'analysis:review', 'platform_reports:manage', 'platform_reports:approve',
        'legal_requests:manage', 'legal_requests:approve', 'escalations:manage',
        'correlations:manage', 'correlations:review', 'reports:export', 'reports:verify',
        'audit:read_institution', 'mfa:reset_users',
    ],
    'CASE_MANAGER': [
        'cases:create', 'cases:read_institution', 'cases:update', 'cases:assign', 'cases:transfer',
        'cases:close_approve', 'cases:reopen', 'evidence:upload', 'evidence:read',
        'evidence:download', 'evidence:verify', 'evidence:custody_manage',
        'analysis:create', 'analysis:review', 'platform_reports:manage', 'platform_reports:approve',
        'legal_requests:manage', 'escalations:manage', 'correlations:manage', 'correlations:review',
        'reports:export',
    ],
    'INVESTIGATOR': [
        'cases:create', 'cases:read_assigned', 'cases:update_assigned',
        'evidence:upload', 'evidence:read_assigned', 'evidence:download_assigned', 'evidence:verify',
        'analysis:create', 'correlations:manage',
    ],
    'EVIDENCE_OFFICER': [
        'cases:read_assigned', 'evidence:upload', 'evidence:read_assigned',
        'evidence:download_assigned', 'evidence:verify', 'evidence:custody_manage',
    ],
    'LEGAL_REVIEWER': [
        'cases:read_assigned', 'evidence:read_assigned', 'evidence:download_assigned',
        'evidence:custody_manage', 'analysis:review', 'legal_requests:manage',
        'legal_requests:approve', 'escalations:manage', 'correlations:review',
        'reports:export', 'reports:verify',
    ],
    'PLATFORM_REPORT_OFFICER': [
        'cases:read_institution', 'platform_reports:manage', 'platform_reports:approve',
        'escalations:manage',
    ],
    'AUDITOR': [
        'cases:read_institution', 'evidence:read', 'evidence:download', 'evidence:verify',
        'reports:export', 'reports:verify', 'audit:read_institution',
    ],
    'READ_ONLY': [
        'cases:read_institution', 'evidence:read',
    ],
}
