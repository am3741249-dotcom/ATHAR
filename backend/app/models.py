from datetime import datetime, timezone
from sqlalchemy import String, Text, DateTime, ForeignKey, Integer, Boolean, UniqueConstraint, Index, text
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base

def utcnow():
    return datetime.now(timezone.utc)

class Institution(Base):
    __tablename__ = 'institutions'
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    retention_days_default: Mapped[int] = mapped_column(Integer, default=365, server_default=text('365'))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class User(Base):
    __tablename__ = 'users'
    __table_args__ = (Index('uq_exclusive_root_owner', 'role', unique=True, sqlite_where=text("role = 'ROOT_OWNER'"), postgresql_where=text("role = 'ROOT_OWNER'")),)
    id: Mapped[int] = mapped_column(primary_key=True)
    institution_id: Mapped[int | None] = mapped_column(ForeignKey('institutions.id'), index=True, nullable=True)
    username: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(300))
    role: Mapped[str] = mapped_column(String(40), default='INVESTIGATOR')
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    mfa_secret_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    mfa_last_counter: Mapped[int] = mapped_column(Integer, default=0)
    backup_codes_json: Mapped[str] = mapped_column(Text, default='[]')
    webauthn_credentials_json: Mapped[str] = mapped_column(Text, default='[]')
    failed_login_count: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    session_version: Mapped[int] = mapped_column(Integer, default=0)
    password_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_reauth_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sso_provider: Mapped[str | None] = mapped_column(String(50), nullable=True)
    sso_subject: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class UserPermission(Base):
    __tablename__ = 'user_permissions'
    __table_args__ = (UniqueConstraint('user_id', 'permission', name='uq_user_permission'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    institution_id: Mapped[int | None] = mapped_column(ForeignKey('institutions.id'), index=True, nullable=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), index=True)
    permission: Mapped[str] = mapped_column(String(80))
    granted: Mapped[bool] = mapped_column(Boolean, default=True)
    granted_by_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class UserSession(Base):
    __tablename__ = 'user_sessions'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), index=True)
    token_jti: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    ip_address: Mapped[str] = mapped_column(String(64), default='')
    user_agent: Mapped[str] = mapped_column(String(500), default='')
    mfa_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    revoked_reason: Mapped[str] = mapped_column(String(200), default='')
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class RefreshToken(Base):
    __tablename__ = 'refresh_tokens'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), index=True)
    session_id: Mapped[int | None] = mapped_column(ForeignKey('user_sessions.id'), nullable=True)
    family_id: Mapped[str] = mapped_column(String(64), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    replaced_by_id: Mapped[int | None] = mapped_column(ForeignKey('refresh_tokens.id'), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class LoginAttempt(Base):
    __tablename__ = 'login_attempts'
    __table_args__ = (Index('ix_login_attempts_user_time', 'username', 'created_at'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(100), index=True)
    ip_address: Mapped[str] = mapped_column(String(64), default='', index=True)
    success: Mapped[bool] = mapped_column(Boolean, default=False)
    failure_reason: Mapped[str] = mapped_column(String(120), default='')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class SSOProvider(Base):
    __tablename__ = 'sso_providers'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    protocol: Mapped[str] = mapped_column(String(20))  # OIDC | SAML
    issuer_url: Mapped[str] = mapped_column(Text, default='')
    client_id: Mapped[str] = mapped_column(String(255), default='')
    metadata_url: Mapped[str] = mapped_column(Text, default='')
    default_institution_id: Mapped[int | None] = mapped_column(ForeignKey('institutions.id'), nullable=True)
    default_role: Mapped[str] = mapped_column(String(40), default='READ_ONLY')
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class Case(Base):
    __tablename__ = 'cases'
    __table_args__ = (Index('ix_cases_tenant_status', 'institution_id', 'status'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    reference: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey('institutions.id'), index=True)
    title: Mapped[str] = mapped_column(String(250))
    description: Mapped[str] = mapped_column(Text, default='')
    category: Mapped[str] = mapped_column(String(50))
    severity: Mapped[str] = mapped_column(String(20), default='MEDIUM')
    priority: Mapped[str] = mapped_column(String(20), default='NORMAL')
    status: Mapped[str] = mapped_column(String(40), default='NEW')
    assigned_to_id: Mapped[int | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    supervisor_id: Mapped[int | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    legal_reviewer_id: Mapped[int | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    closure_requested_by_id: Mapped[int | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    closure_approved_by_id: Mapped[int | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    created_by_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    retention_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    closure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

class CaseLink(Base):
    __tablename__ = 'case_links'
    __table_args__ = (UniqueConstraint('source_case_id', 'target_case_id', 'link_type', name='uq_case_link'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey('institutions.id'), index=True)
    source_case_id: Mapped[int] = mapped_column(ForeignKey('cases.id'), index=True)
    target_case_id: Mapped[int] = mapped_column(ForeignKey('cases.id'), index=True)
    link_type: Mapped[str] = mapped_column(String(40), default='RELATED')
    reason: Mapped[str] = mapped_column(Text, default='')
    created_by_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class CaseNote(Base):
    __tablename__ = 'case_notes'
    id: Mapped[int] = mapped_column(primary_key=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey('institutions.id'), index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey('cases.id'), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    body: Mapped[str] = mapped_column(Text)
    visibility: Mapped[str] = mapped_column(String(20), default='INTERNAL')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class SocialAccount(Base):
    __tablename__ = 'social_accounts'
    __table_args__ = (UniqueConstraint('institution_id', 'platform', 'public_id', name='uq_account_public_id'),
                      UniqueConstraint('institution_id', 'platform', 'profile_url', name='uq_account_profile_url'))
    id: Mapped[int] = mapped_column(primary_key=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey('institutions.id'), index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey('cases.id'), index=True)
    platform: Mapped[str] = mapped_column(String(40))
    profile_url: Mapped[str] = mapped_column(Text)
    public_id: Mapped[str] = mapped_column(String(250))
    username: Mapped[str] = mapped_column(String(150), default='')
    display_name: Mapped[str] = mapped_column(String(200), default='')
    verification_status: Mapped[str] = mapped_column(String(30), default='UNVERIFIED')
    impersonation_assessment: Mapped[str] = mapped_column(String(40), default='UNASSESSED')
    notes: Mapped[str] = mapped_column(Text, default='')
    discovered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class OfficialAccount(Base):
    __tablename__ = 'official_accounts'
    __table_args__ = (UniqueConstraint('institution_id', 'platform', 'public_id', name='uq_official_account_public_id'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey('institutions.id'), index=True)
    platform: Mapped[str] = mapped_column(String(40))
    official_url: Mapped[str] = mapped_column(Text)
    public_id: Mapped[str] = mapped_column(String(250))
    display_name: Mapped[str] = mapped_column(String(200), default='')
    verified_by_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    verification_reference: Mapped[str] = mapped_column(String(200), default='')
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class PublicContent(Base):
    __tablename__ = 'public_content'
    id: Mapped[int] = mapped_column(primary_key=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey('institutions.id'), index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey('cases.id'), index=True)
    account_id: Mapped[int | None] = mapped_column(ForeignKey('social_accounts.id'), nullable=True)
    platform: Mapped[str] = mapped_column(String(40))
    content_type: Mapped[str] = mapped_column(String(30), default='POST')  # POST|COMMENT|PROFILE|IMAGE|LINK
    content_url: Mapped[str] = mapped_column(Text)
    text_excerpt: Mapped[str] = mapped_column(Text, default='')
    media_urls_json: Mapped[str] = mapped_column(Text, default='[]')
    external_links_json: Mapped[str] = mapped_column(Text, default='[]')
    interaction_metrics_json: Mapped[str] = mapped_column(Text, default='{}')
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    collection_method: Mapped[str] = mapped_column(String(40), default='INVESTIGATOR_SUBMITTED')
    collection_source: Mapped[str] = mapped_column(String(200), default='Manual Investigator Submission')
    collection_limitations: Mapped[str] = mapped_column(Text, default='Investigator-submitted public record; not independently authenticated.')
    source_status: Mapped[str] = mapped_column(String(30), default='USER_SUBMITTED')

class Evidence(Base):
    __tablename__ = 'evidence'
    id: Mapped[int] = mapped_column(primary_key=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey('institutions.id'), index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey('cases.id'), index=True)
    original_filename: Mapped[str] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(120))
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    storage_path: Mapped[str] = mapped_column(Text)
    storage_backend: Mapped[str] = mapped_column(String(40), default='local_encrypted_filesystem')
    worm_immutable: Mapped[bool] = mapped_column(Boolean, default=False)
    malware_scan_status: Mapped[str] = mapped_column(String(30), default='NOT_SCANNED')
    malware_scanner: Mapped[str] = mapped_column(String(80), default='')
    legal_hold: Mapped[bool] = mapped_column(Boolean, default=False)
    sealed: Mapped[bool] = mapped_column(Boolean, default=False)
    retention_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source_url: Mapped[str] = mapped_column(Text, default='')
    collection_method: Mapped[str] = mapped_column(String(40), default='USER_SUBMITTED')
    collected_by_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class CustodyEvent(Base):
    __tablename__ = 'custody_events'
    __table_args__ = (UniqueConstraint('evidence_id', 'sequence_no', name='uq_custody_sequence'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    evidence_id: Mapped[int] = mapped_column(ForeignKey('evidence.id'), index=True)
    sequence_no: Mapped[int] = mapped_column(Integer)
    actor_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    event_type: Mapped[str] = mapped_column(String(30))
    description: Mapped[str] = mapped_column(Text, default='')
    previous_hash: Mapped[str] = mapped_column(String(64))
    event_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class CustodyCheckpoint(Base):
    __tablename__ = 'custody_checkpoints'
    id: Mapped[int] = mapped_column(primary_key=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey('institutions.id'), index=True)
    evidence_id: Mapped[int] = mapped_column(ForeignKey('evidence.id'), index=True)
    sequence_no: Mapped[int] = mapped_column(Integer)
    head_hash: Mapped[str] = mapped_column(String(64))
    checkpoint_signature: Mapped[str] = mapped_column(String(64))
    external_sink_path: Mapped[str] = mapped_column(Text, default='')
    created_by_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class AnalysisFinding(Base):
    __tablename__ = 'analysis_findings'
    id: Mapped[int] = mapped_column(primary_key=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey('institutions.id'), index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey('cases.id'), index=True)
    content_id: Mapped[int | None] = mapped_column(ForeignKey('public_content.id'), nullable=True)
    classification: Mapped[str] = mapped_column(String(50))
    original_classification: Mapped[str] = mapped_column(String(50), default='')
    confidence: Mapped[int] = mapped_column(Integer)
    evidence_ids_json: Mapped[str] = mapped_column(Text, default='[]')
    contextual_factors_json: Mapped[str] = mapped_column(Text, default='[]')
    language_detected: Mapped[str] = mapped_column(String(20), default='unknown')
    created_by_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    excerpt: Mapped[str] = mapped_column(Text, default='')
    explanation: Mapped[str] = mapped_column(Text)
    limitations: Mapped[str] = mapped_column(Text, default='')
    rule_version: Mapped[str] = mapped_column(String(40), default='rules-0.3')
    reviewer_status: Mapped[str] = mapped_column(String(30), default='PENDING')
    reviewed_by_id: Mapped[int | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    reviewer_notes: Mapped[str] = mapped_column(Text, default='')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

class IntelligenceCorrelation(Base):
    __tablename__ = 'intelligence_correlations'
    id: Mapped[int] = mapped_column(primary_key=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey('institutions.id'), index=True)
    source_case_id: Mapped[int] = mapped_column(ForeignKey('cases.id'), index=True)
    target_case_id: Mapped[int] = mapped_column(ForeignKey('cases.id'), index=True)
    correlation_type: Mapped[str] = mapped_column(String(60))
    related_records_json: Mapped[str] = mapped_column(Text, default='[]')
    evidence_ids_json: Mapped[str] = mapped_column(Text, default='[]')
    reason: Mapped[str] = mapped_column(Text)
    confidence: Mapped[int] = mapped_column(Integer, default=50)
    limitations: Mapped[str] = mapped_column(Text, default='Correlation indicates repeated public records only; it is not proof of identity, shared ownership, or coordination.')
    reviewer_status: Mapped[str] = mapped_column(String(30), default='PENDING')
    reviewed_by_id: Mapped[int | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    reviewer_notes: Mapped[str] = mapped_column(Text, default='')
    created_by_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

class PlatformReport(Base):
    __tablename__ = 'platform_reports'
    id: Mapped[int] = mapped_column(primary_key=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey('institutions.id'), index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey('cases.id'), index=True)
    platform: Mapped[str] = mapped_column(String(40))
    report_category: Mapped[str] = mapped_column(String(60))
    account_url: Mapped[str] = mapped_column(Text, default='')
    content_url: Mapped[str] = mapped_column(Text, default='')
    policy_category: Mapped[str] = mapped_column(String(100), default='')
    status: Mapped[str] = mapped_column(String(40), default='DRAFT')
    official_reference: Mapped[str] = mapped_column(String(150), default='')
    response_evidence_id: Mapped[int | None] = mapped_column(ForeignKey('evidence.id'), nullable=True)
    submission_method: Mapped[str] = mapped_column(String(40), default='MANUAL_OFFICIAL_CHANNEL')
    response_notes: Mapped[str] = mapped_column(Text, default='')
    outcome_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    no_response_deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by_id: Mapped[int | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    created_by_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

class LegalRequest(Base):
    __tablename__ = 'legal_requests'
    id: Mapped[int] = mapped_column(primary_key=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey('institutions.id'), index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey('cases.id'), index=True)
    request_type: Mapped[str] = mapped_column(String(50))
    account_identifier: Mapped[str] = mapped_column(String(300))
    legal_basis: Mapped[str] = mapped_column(Text)
    requesting_authority: Mapped[str] = mapped_column(String(200))
    approval_authority: Mapped[str] = mapped_column(String(200), default='')
    destination: Mapped[str] = mapped_column(String(200))
    reference_number: Mapped[str] = mapped_column(String(150), default='')
    court_order_reference: Mapped[str] = mapped_column(String(150), default='')
    international_coop_ref: Mapped[str] = mapped_column(String(150), default='')
    evidence_ids_json: Mapped[str] = mapped_column(Text, default='[]')
    status: Mapped[str] = mapped_column(String(40), default='DRAFT')
    requested_categories: Mapped[str] = mapped_column(Text, default='')
    response_classification: Mapped[str] = mapped_column(String(50), default='NOT_RECEIVED')
    response_notes: Mapped[str] = mapped_column(Text, default='')
    response_evidence_id: Mapped[int | None] = mapped_column(ForeignKey('evidence.id'), nullable=True)
    retention_deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    followup_interval_hours: Mapped[int] = mapped_column(Integer, default=72)
    next_followup_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    approved_by_id: Mapped[int | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class Escalation(Base):
    __tablename__ = 'escalations'
    id: Mapped[int] = mapped_column(primary_key=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey('institutions.id'), index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey('cases.id'), index=True)
    platform_report_id: Mapped[int | None] = mapped_column(ForeignKey('platform_reports.id'), nullable=True)
    destination: Mapped[str] = mapped_column(String(200))
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(40), default='PREPARED')
    reference_number: Mapped[str] = mapped_column(String(150), default='')
    followup_interval_hours: Mapped[int] = mapped_column(Integer, default=72)
    next_followup_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class SystemConfig(Base):
    __tablename__ = 'system_config'
    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    value: Mapped[str] = mapped_column(Text, default='')
    description: Mapped[str] = mapped_column(Text, default='')
    updated_by_id: Mapped[int | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

class BackupRecord(Base):
    __tablename__ = 'backup_records'
    id: Mapped[int] = mapped_column(primary_key=True)
    filename: Mapped[str] = mapped_column(String(500))
    backup_type: Mapped[str] = mapped_column(String(40), default='SQLITE_SNAPSHOT')
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    sha256: Mapped[str] = mapped_column(String(64), default='')
    notes: Mapped[str] = mapped_column(Text, default='')
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class AuditEvent(Base):
    __tablename__ = 'audit_events'
    id: Mapped[int] = mapped_column(primary_key=True)
    institution_id: Mapped[int | None] = mapped_column(ForeignKey('institutions.id'), index=True, nullable=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    action: Mapped[str] = mapped_column(String(80), index=True)
    object_type: Mapped[str] = mapped_column(String(50))
    object_id: Mapped[str] = mapped_column(String(80))
    details: Mapped[str] = mapped_column(Text, default='')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
