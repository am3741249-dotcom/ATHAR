"""Test-only environment. Runs before any test module imports `app.config`.

Fresh, unpredictable credentials are generated per test session; nothing is
hardcoded and production configuration/validation is untouched.
"""
import os
import secrets

for _name in (
    'BOOTSTRAP_TOKEN',         # Root bootstrap credential (>= 32 chars)
    'ROOT_RECOVERY_TOKEN',
    'JWT_SECRET',
    'MFA_ENCRYPTION_KEY',
    'EVIDENCE_ENCRYPTION_KEY',
    'CUSTODY_HMAC_KEY',
    'CHECKPOINT_HMAC_KEY',
):
    os.environ[_name] = secrets.token_urlsafe(48)
