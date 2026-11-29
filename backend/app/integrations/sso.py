from __future__ import annotations
import hashlib, hmac
from .. import config

def verify_sso_assertion_signature(provider_name: str, subject: str, username: str, provided_signature: str) -> bool:
    """
    Verify an assertion HMAC signature derived from the deployment's SSO signing secret
    (OIDC_CLIENT_SECRET or SAML_IDP_CERT_SHA256). For full live IdP validation, configure
    OIDC JWKS / SAML XMLDSig verification with your enterprise IdP credentials.
    """
    key = config.OIDC_CLIENT_SECRET or config.SAML_IDP_CERT_SHA256
    if not key:
        return False
    msg = f'{provider_name}:{subject}:{username}'.encode('utf-8')
    expected = hmac.new(key.encode('utf-8'), msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, provided_signature)

def sanitize_sso_role(claimed_role: str | None, default_role: str) -> str:
    """
    SECURITY INVARIANT:
    External identity providers (OIDC / SAML) can NEVER assign or promote any account to ROOT_OWNER.
    """
    allowed = {
        'SECURITY_DIRECTOR', 'CASE_MANAGER', 'INVESTIGATOR', 'EVIDENCE_OFFICER',
        'LEGAL_REVIEWER', 'PLATFORM_REPORT_OFFICER', 'AUDITOR', 'READ_ONLY',
    }
    if claimed_role == 'ROOT_OWNER':
        raise PermissionError('External identity providers cannot assign or promote to ROOT_OWNER')
    if claimed_role and claimed_role in allowed:
        return claimed_role
    return default_role if default_role in allowed else 'READ_ONLY'

def build_saml_sp_metadata() -> str:
    entity_id = config.SAML_ENTITY_ID
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<EntityDescriptor xmlns="urn:oasis:names:tc:SAML:2.0:metadata" entityID="{entity_id}">
  <SPSSODescriptor AuthnRequestsSigned="false" WantAssertionsSigned="true" protocolSupportEnumeration="urn:oasis:names:tc:SAML:2.0:protocol">
    <AssertionConsumerService Binding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST" Location="/api/v1/auth/sso/saml/acs" index="1"/>
  </SPSSODescriptor>
</EntityDescriptor>'''
