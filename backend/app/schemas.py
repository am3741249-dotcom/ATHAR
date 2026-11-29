from pydantic import BaseModel, Field
from typing import Literal, Any

class BootstrapRoot(BaseModel):
    bootstrap_token: str = Field(min_length=20, max_length=500)
    username: str = Field(min_length=3, max_length=100)
    password: str = Field(min_length=12, max_length=256)

class RootRecoveryRequest(BaseModel):
    recovery_token: str = Field(min_length=20, max_length=500)
    username: str = Field(min_length=3, max_length=100)
    new_password: str = Field(min_length=12, max_length=256)
    reset_mfa: bool = True

class LoginRequest(BaseModel):
    username: str = Field(min_length=3, max_length=100)
    password: str = Field(min_length=1, max_length=256)
    totp_code: str | None = Field(default=None, min_length=6, max_length=8)
    recovery_code: str | None = Field(default=None, min_length=6, max_length=32)

class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(min_length=20, max_length=500)

class ReauthRequest(BaseModel):
    password: str = Field(min_length=1, max_length=256)
    totp_code: str | None = Field(default=None, min_length=6, max_length=8)

class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=12, max_length=256)
    totp_code: str | None = Field(default=None, min_length=6, max_length=8)

class MfaResetRequest(BaseModel):
    reason: str = Field(min_length=10, max_length=2000)

class WebAuthnRegisterComplete(BaseModel):
    credential_id: str = Field(min_length=8, max_length=512)
    public_key_b64: str = Field(min_length=16, max_length=4096)
    label: str = Field(default='Security Key', min_length=2, max_length=100)
    challenge: str = Field(min_length=16, max_length=256)

class SSOProviderCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    protocol: Literal['OIDC', 'SAML']
    issuer_url: str = Field(default='', max_length=2000)
    client_id: str = Field(default='', max_length=255)
    metadata_url: str = Field(default='', max_length=2000)
    default_institution_id: int | None = None
    default_role: Literal['SECURITY_DIRECTOR','CASE_MANAGER','INVESTIGATOR','EVIDENCE_OFFICER','LEGAL_REVIEWER','PLATFORM_REPORT_OFFICER','AUDITOR','READ_ONLY'] = 'READ_ONLY'
    enabled: bool = False

class SSOCallbackRequest(BaseModel):
    provider_name: str = Field(min_length=2, max_length=100)
    subject: str = Field(min_length=2, max_length=255)
    username: str = Field(min_length=3, max_length=100)
    claimed_role: str | None = Field(default=None, max_length=40)
    assertion_signature: str = Field(min_length=8, max_length=512)

class InstitutionCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40, pattern=r'^[A-Za-z0-9_-]+$')
    name: str = Field(min_length=2, max_length=200)
    retention_days_default: int = Field(default=365, ge=30, le=3650)

class InstitutionUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    active: bool | None = None
    retention_days_default: int | None = Field(default=None, ge=30, le=3650)

class UserCreate(BaseModel):
    institution_id: int
    username: str = Field(min_length=3, max_length=100)
    password: str = Field(min_length=12, max_length=256)
    role: Literal['SECURITY_DIRECTOR','CASE_MANAGER','INVESTIGATOR','EVIDENCE_OFFICER','LEGAL_REVIEWER','PLATFORM_REPORT_OFFICER','AUDITOR','READ_ONLY']

class UserRoleUpdate(BaseModel):
    role: Literal['SECURITY_DIRECTOR','CASE_MANAGER','INVESTIGATOR','EVIDENCE_OFFICER','LEGAL_REVIEWER','PLATFORM_REPORT_OFFICER','AUDITOR','READ_ONLY']

class UserPermissionUpdate(BaseModel):
    permission: str = Field(min_length=3, max_length=80)
    granted: bool = True

class CaseCreate(BaseModel):
    reference: str = Field(min_length=4, max_length=50)
    title: str = Field(min_length=3, max_length=250)
    description: str = Field(default='', max_length=10000)
    category: Literal['THREAT','IMPERSONATION','HARASSMENT','DEFAMATION_POTENTIAL','EXTORTION','FRAUD','PRIVATE_INFORMATION_EXPOSURE','MISINFORMATION_REVIEW','OTHER']
    severity: Literal['LOW','MEDIUM','HIGH','CRITICAL'] = 'MEDIUM'
    priority: Literal['LOW','NORMAL','HIGH','URGENT'] = 'NORMAL'

class CaseStatusUpdate(BaseModel):
    status: Literal['NEW','TRIAGED','UNDER_INVESTIGATION','AWAITING_EVIDENCE','AWAITING_PLATFORM_RESPONSE','UNDER_LEGAL_REVIEW','ESCALATED','RESOLVED','CLOSED','REJECTED']
    reason: str = Field(default='', max_length=4000)

class ClosureRequest(BaseModel):
    reason: str = Field(min_length=10, max_length=4000)

class AssignmentUpdate(BaseModel):
    assigned_to_id: int | None = None
    supervisor_id: int | None = None
    legal_reviewer_id: int | None = None
    reason: str = Field(min_length=5, max_length=2000)

class CaseTransferRequest(BaseModel):
    new_assigned_to_id: int | None = None
    new_supervisor_id: int | None = None
    new_institution_id: int | None = None
    reason: str = Field(min_length=10, max_length=2000)

class CaseLinkCreate(BaseModel):
    target_case_id: int
    link_type: Literal['RELATED','DUPLICATE','ESCALATION_OF','CAMPAIGN_LINK'] = 'RELATED'
    reason: str = Field(min_length=5, max_length=2000)

class CaseNoteCreate(BaseModel):
    body: str = Field(min_length=2, max_length=10000)

class AccountCreate(BaseModel):
    platform: Literal['FACEBOOK','INSTAGRAM','X','TIKTOK','YOUTUBE','OTHER']
    profile_url: str = Field(min_length=8, max_length=2000)
    public_id: str = Field(min_length=1, max_length=250)
    username: str = Field(default='', max_length=150)
    display_name: str = Field(default='', max_length=200)
    notes: str = Field(default='', max_length=4000)

class OfficialAccountCreate(BaseModel):
    platform: str = Field(min_length=1, max_length=40)
    official_url: str = Field(min_length=8, max_length=2000)
    public_id: str = Field(min_length=1, max_length=250)
    display_name: str = Field(default='', max_length=200)
    verification_reference: str = Field(min_length=3, max_length=200)

class PublicContentCreate(BaseModel):
    platform: str = Field(min_length=1, max_length=40)
    content_type: Literal['POST','COMMENT','PROFILE','IMAGE','LINK'] = 'POST'
    content_url: str = Field(min_length=8, max_length=2000)
    text_excerpt: str = Field(default='', max_length=10000)
    media_urls: list[str] = Field(default_factory=list, max_length=20)
    external_links: list[str] = Field(default_factory=list, max_length=20)
    interaction_metrics: dict[str, Any] = Field(default_factory=dict)
    account_id: int | None = None
    published_at: str | None = None
    collection_method: Literal['INVESTIGATOR_SUBMITTED','OFFICIAL_API','AUTHORIZED_EXPORT'] = 'INVESTIGATOR_SUBMITTED'
    collection_source: str = Field(default='Manual Investigator Submission', max_length=200)
    collection_limitations: str = Field(default='Investigator-submitted public record; not independently authenticated.', max_length=2000)

class AnalysisCreate(BaseModel):
    text: str = Field(min_length=1, max_length=20000)
    content_id: int | None = None
    evidence_ids: list[int] = Field(default_factory=list, max_length=50)

class AnalysisReview(BaseModel):
    reviewer_status: Literal['CONFIRMED','CORRECTED','DISMISSED']
    corrected_classification: Literal['THREAT','IMPERSONATION','HARASSMENT','DEFAMATION_POTENTIAL','EXTORTION','FRAUD','PRIVATE_INFORMATION_EXPOSURE','MISINFORMATION_REVIEW','OTHER_POLICY_VIOLATION','NO_VIOLATION_ESTABLISHED','NEEDS_HUMAN_REVIEW'] | None = None
    notes: str = Field(min_length=5, max_length=4000)

class CorrelationCreate(BaseModel):
    source_case_id: int
    target_case_id: int
    correlation_type: Literal['REPEATED_PUBLIC_IDENTIFIER','REPEATED_PUBLIC_URL','REPEATED_PUBLIC_LINK','REPEATED_CONTENT_REFERENCE','REPEATED_IMPERSONATION_INDICATOR','DOCUMENTED_PUBLIC_CAMPAIGN']
    related_records: list[str] = Field(default_factory=list, max_length=50)
    evidence_ids: list[int] = Field(default_factory=list, max_length=50)
    reason: str = Field(min_length=10, max_length=4000)
    confidence: int = Field(default=50, ge=0, le=100)
    limitations: str = Field(default='Correlation indicates repeated public records only; it is not proof of identity, shared ownership, or coordination.', max_length=4000)

class CorrelationReview(BaseModel):
    reviewer_status: Literal['APPROVED','REJECTED']
    notes: str = Field(min_length=5, max_length=4000)

class ReportCreate(BaseModel):
    platform: str = Field(min_length=1, max_length=40)
    report_category: str = Field(min_length=2, max_length=60)
    account_url: str = Field(default='', max_length=2000)
    content_url: str = Field(default='', max_length=2000)
    policy_category: str = Field(default='', max_length=100)

class PlatformReportUpdate(BaseModel):
    status: Literal['READY_FOR_REVIEW','APPROVED','SUBMITTED','UNDER_REVIEW','NO_RESPONSE','REJECTED','APPEAL_SUBMITTED','ESCALATED','CONTENT_REMOVED','ACCOUNT_RESTRICTED','ACCOUNT_DISABLED','NO_ACTION','CLOSED']
    official_reference: str = Field(default='', max_length=150)
    response_notes: str = Field(default='', max_length=5000)
    outcome_verified: bool = False
    response_evidence_id: int | None = None

class LegalRequestCreate(BaseModel):
    request_type: Literal['PRESERVATION','LAWFUL_DISCLOSURE','COURT_ORDER','LAW_ENFORCEMENT','INTERNATIONAL_COOPERATION']
    account_identifier: str = Field(min_length=1, max_length=300)
    legal_basis: str = Field(min_length=20, max_length=5000)
    requesting_authority: str = Field(min_length=2, max_length=200)
    destination: str = Field(min_length=2, max_length=200)
    requested_categories: str = Field(default='', max_length=3000)
    court_order_reference: str = Field(default='', max_length=150)
    international_coop_ref: str = Field(default='', max_length=150)
    evidence_ids: list[int] = Field(default_factory=list, max_length=50)
    followup_interval_hours: int = Field(default=72, ge=1, le=2160)

class LegalRequestDecision(BaseModel):
    decision: Literal['APPROVED','REJECTED']
    approval_authority: str = Field(min_length=2, max_length=200)
    notes: str = Field(min_length=5, max_length=4000)

class LegalRequestStatusUpdate(BaseModel):
    status: Literal['SUBMITTED','ACKNOWLEDGED','RESPONSE_RECEIVED','UNDER_LEGAL_REVIEW','CLOSED']
    reference_number: str = Field(default='', max_length=150)
    response_classification: Literal['NOT_RECEIVED','METADATA','SUBSCRIBER_DATA','CONTENT_DATA','OTHER_RESTRICTED','NONE'] = 'NOT_RECEIVED'
    response_notes: str = Field(default='', max_length=5000)
    response_evidence_id: int | None = None
    retention_deadline: str | None = None

class EscalationCreate(BaseModel):
    destination: str = Field(min_length=2, max_length=200)
    reason: str = Field(min_length=10, max_length=5000)
    platform_report_id: int | None = None
    followup_interval_hours: int = Field(default=72, ge=1, le=2160)
    next_followup_at: str | None = None

class CustodyEventCreate(BaseModel):
    event_type: Literal['TRANSFERRED','REVIEWED','SEALED','LEGAL_HOLD','RELEASED','EXPORTED']
    description: str = Field(min_length=5, max_length=2000)
    approval_reference: str = Field(default='', max_length=200)

class EscalationUpdate(BaseModel):
    status: Literal['PREPARED','APPROVED','SUBMITTED','ACKNOWLEDGED','FOLLOW_UP_SENT','RESOLVED','CLOSED']
    reference_number: str = Field(default='', max_length=150)
    notes: str = Field(default='', max_length=4000)
    next_followup_at: str | None = None

class SystemConfigUpdate(BaseModel):
    key: str = Field(min_length=2, max_length=100, pattern=r'^[A-Za-z0-9_.-]+$')
    value: str = Field(max_length=4000)
    description: str = Field(default='', max_length=1000)

class BackupCreateRequest(BaseModel):
    notes: str = Field(default='', max_length=1000)

class ReportVerifyPayload(BaseModel):
    report: dict[str, Any]
