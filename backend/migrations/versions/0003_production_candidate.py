"""Production candidate additive schema migration: sessions, refresh tokens, SSO,
granular permissions, correlations, checkpoints, case links, system config, backups,
and forensic/legal metadata columns.

Revision ID: 0003_production_candidate
Revises: 0002_legal_response_evidence
"""
from alembic import op
import sqlalchemy as sa

revision = '0003_production_candidate'
down_revision = '0002_legal_response_evidence'
branch_labels = None
depends_on = None

def _has_table(inspector, table_name: str) -> bool:
    return table_name in set(inspector.get_table_names())

def _add_column_if_missing(inspector, table_name: str, column: sa.Column):
    if not _has_table(inspector, table_name):
        return
    cols = {c['name'] for c in inspector.get_columns(table_name)}
    if column.name not in cols:
        op.add_column(table_name, column)

def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    # 1. Additive columns on existing tables (preserving all existing data)
    _add_column_if_missing(inspector, 'institutions', sa.Column('retention_days_default', sa.Integer(), nullable=False, server_default='365'))

    _add_column_if_missing(inspector, 'users', sa.Column('webauthn_credentials_json', sa.Text(), nullable=False, server_default='[]'))
    _add_column_if_missing(inspector, 'users', sa.Column('session_version', sa.Integer(), nullable=False, server_default='0'))
    _add_column_if_missing(inspector, 'users', sa.Column('password_changed_at', sa.DateTime(timezone=True), nullable=True))
    _add_column_if_missing(inspector, 'users', sa.Column('last_login_at', sa.DateTime(timezone=True), nullable=True))
    _add_column_if_missing(inspector, 'users', sa.Column('last_reauth_at', sa.DateTime(timezone=True), nullable=True))
    _add_column_if_missing(inspector, 'users', sa.Column('sso_provider', sa.String(50), nullable=True))
    _add_column_if_missing(inspector, 'users', sa.Column('sso_subject', sa.String(255), nullable=True))

    _add_column_if_missing(inspector, 'cases', sa.Column('retention_until', sa.DateTime(timezone=True), nullable=True))

    _add_column_if_missing(inspector, 'public_content', sa.Column('content_type', sa.String(30), nullable=False, server_default='POST'))
    _add_column_if_missing(inspector, 'public_content', sa.Column('media_urls_json', sa.Text(), nullable=False, server_default='[]'))
    _add_column_if_missing(inspector, 'public_content', sa.Column('external_links_json', sa.Text(), nullable=False, server_default='[]'))
    _add_column_if_missing(inspector, 'public_content', sa.Column('interaction_metrics_json', sa.Text(), nullable=False, server_default='{}'))
    _add_column_if_missing(inspector, 'public_content', sa.Column('collection_source', sa.String(200), nullable=False, server_default='Manual Investigator Submission'))
    _add_column_if_missing(inspector, 'public_content', sa.Column('collection_limitations', sa.Text(), nullable=False, server_default='Investigator-submitted public record; not independently authenticated.'))

    _add_column_if_missing(inspector, 'evidence', sa.Column('storage_backend', sa.String(40), nullable=False, server_default='local_encrypted_filesystem'))
    _add_column_if_missing(inspector, 'evidence', sa.Column('worm_immutable', sa.Boolean(), nullable=False, server_default=sa.false()))
    _add_column_if_missing(inspector, 'evidence', sa.Column('malware_scan_status', sa.String(30), nullable=False, server_default='NOT_SCANNED'))
    _add_column_if_missing(inspector, 'evidence', sa.Column('malware_scanner', sa.String(80), nullable=False, server_default=''))
    _add_column_if_missing(inspector, 'evidence', sa.Column('legal_hold', sa.Boolean(), nullable=False, server_default=sa.false()))
    _add_column_if_missing(inspector, 'evidence', sa.Column('sealed', sa.Boolean(), nullable=False, server_default=sa.false()))
    _add_column_if_missing(inspector, 'evidence', sa.Column('retention_until', sa.DateTime(timezone=True), nullable=True))

    _add_column_if_missing(inspector, 'analysis_findings', sa.Column('original_classification', sa.String(50), nullable=False, server_default=''))
    _add_column_if_missing(inspector, 'analysis_findings', sa.Column('contextual_factors_json', sa.Text(), nullable=False, server_default='[]'))
    _add_column_if_missing(inspector, 'analysis_findings', sa.Column('language_detected', sa.String(20), nullable=False, server_default='unknown'))

    _add_column_if_missing(inspector, 'platform_reports', sa.Column('submitted_at', sa.DateTime(timezone=True), nullable=True))
    _add_column_if_missing(inspector, 'platform_reports', sa.Column('no_response_deadline_at', sa.DateTime(timezone=True), nullable=True))
    _add_column_if_missing(inspector, 'platform_reports', sa.Column('approved_by_id', sa.Integer(), nullable=True))

    _add_column_if_missing(inspector, 'legal_requests', sa.Column('court_order_reference', sa.String(150), nullable=False, server_default=''))
    _add_column_if_missing(inspector, 'legal_requests', sa.Column('international_coop_ref', sa.String(150), nullable=False, server_default=''))
    _add_column_if_missing(inspector, 'legal_requests', sa.Column('evidence_ids_json', sa.Text(), nullable=False, server_default='[]'))
    _add_column_if_missing(inspector, 'legal_requests', sa.Column('followup_interval_hours', sa.Integer(), nullable=False, server_default='72'))
    _add_column_if_missing(inspector, 'legal_requests', sa.Column('next_followup_at', sa.DateTime(timezone=True), nullable=True))

    _add_column_if_missing(inspector, 'escalations', sa.Column('followup_interval_hours', sa.Integer(), nullable=False, server_default='72'))

    # 2. New tables (created safely if not already created by 0001 metadata bootstrap)
    if not _has_table(inspector, 'user_permissions'):
        op.create_table(
            'user_permissions',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('institution_id', sa.Integer(), sa.ForeignKey('institutions.id'), nullable=True),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
            sa.Column('permission', sa.String(80), nullable=False),
            sa.Column('granted', sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column('granted_by_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint('user_id', 'permission', name='uq_user_permission'),
        )

    if not _has_table(inspector, 'user_sessions'):
        op.create_table(
            'user_sessions',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
            sa.Column('token_jti', sa.String(64), nullable=False, unique=True),
            sa.Column('ip_address', sa.String(64), nullable=False, server_default=''),
            sa.Column('user_agent', sa.String(500), nullable=False, server_default=''),
            sa.Column('mfa_verified', sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column('revoked', sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column('revoked_reason', sa.String(200), nullable=False, server_default=''),
            sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
            sa.Column('last_seen_at', sa.DateTime(timezone=True), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        )

    if not _has_table(inspector, 'refresh_tokens'):
        op.create_table(
            'refresh_tokens',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
            sa.Column('session_id', sa.Integer(), sa.ForeignKey('user_sessions.id'), nullable=True),
            sa.Column('family_id', sa.String(64), nullable=False),
            sa.Column('token_hash', sa.String(64), nullable=False, unique=True),
            sa.Column('revoked', sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column('replaced_by_id', sa.Integer(), sa.ForeignKey('refresh_tokens.id'), nullable=True),
            sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        )

    if not _has_table(inspector, 'login_attempts'):
        op.create_table(
            'login_attempts',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('username', sa.String(100), nullable=False),
            sa.Column('ip_address', sa.String(64), nullable=False, server_default=''),
            sa.Column('success', sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column('failure_reason', sa.String(120), nullable=False, server_default=''),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        )

    if not _has_table(inspector, 'sso_providers'):
        op.create_table(
            'sso_providers',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('name', sa.String(100), nullable=False, unique=True),
            sa.Column('protocol', sa.String(20), nullable=False),
            sa.Column('issuer_url', sa.Text(), nullable=False, server_default=''),
            sa.Column('client_id', sa.String(255), nullable=False, server_default=''),
            sa.Column('metadata_url', sa.Text(), nullable=False, server_default=''),
            sa.Column('default_institution_id', sa.Integer(), sa.ForeignKey('institutions.id'), nullable=True),
            sa.Column('default_role', sa.String(40), nullable=False, server_default='READ_ONLY'),
            sa.Column('enabled', sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column('created_by_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        )

    if not _has_table(inspector, 'case_links'):
        op.create_table(
            'case_links',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('institution_id', sa.Integer(), sa.ForeignKey('institutions.id'), nullable=False),
            sa.Column('source_case_id', sa.Integer(), sa.ForeignKey('cases.id'), nullable=False),
            sa.Column('target_case_id', sa.Integer(), sa.ForeignKey('cases.id'), nullable=False),
            sa.Column('link_type', sa.String(40), nullable=False, server_default='RELATED'),
            sa.Column('reason', sa.Text(), nullable=False, server_default=''),
            sa.Column('created_by_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint('source_case_id', 'target_case_id', 'link_type', name='uq_case_link'),
        )

    if not _has_table(inspector, 'custody_checkpoints'):
        op.create_table(
            'custody_checkpoints',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('institution_id', sa.Integer(), sa.ForeignKey('institutions.id'), nullable=False),
            sa.Column('evidence_id', sa.Integer(), sa.ForeignKey('evidence.id'), nullable=False),
            sa.Column('sequence_no', sa.Integer(), nullable=False),
            sa.Column('head_hash', sa.String(64), nullable=False),
            sa.Column('checkpoint_signature', sa.String(64), nullable=False),
            sa.Column('external_sink_path', sa.Text(), nullable=False, server_default=''),
            sa.Column('created_by_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        )

    if not _has_table(inspector, 'intelligence_correlations'):
        op.create_table(
            'intelligence_correlations',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('institution_id', sa.Integer(), sa.ForeignKey('institutions.id'), nullable=False),
            sa.Column('source_case_id', sa.Integer(), sa.ForeignKey('cases.id'), nullable=False),
            sa.Column('target_case_id', sa.Integer(), sa.ForeignKey('cases.id'), nullable=False),
            sa.Column('correlation_type', sa.String(60), nullable=False),
            sa.Column('related_records_json', sa.Text(), nullable=False, server_default='[]'),
            sa.Column('evidence_ids_json', sa.Text(), nullable=False, server_default='[]'),
            sa.Column('reason', sa.Text(), nullable=False),
            sa.Column('confidence', sa.Integer(), nullable=False, server_default='50'),
            sa.Column('limitations', sa.Text(), nullable=False, server_default=''),
            sa.Column('reviewer_status', sa.String(30), nullable=False, server_default='PENDING'),
            sa.Column('reviewed_by_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=True),
            sa.Column('reviewer_notes', sa.Text(), nullable=False, server_default=''),
            sa.Column('created_by_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
            sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=True),
        )

    if not _has_table(inspector, 'system_config'):
        op.create_table(
            'system_config',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('key', sa.String(100), nullable=False, unique=True),
            sa.Column('value', sa.Text(), nullable=False, server_default=''),
            sa.Column('description', sa.Text(), nullable=False, server_default=''),
            sa.Column('updated_by_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=True),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        )

    if not _has_table(inspector, 'backup_records'):
        op.create_table(
            'backup_records',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('filename', sa.String(500), nullable=False),
            sa.Column('backup_type', sa.String(40), nullable=False, server_default='SQLITE_SNAPSHOT'),
            sa.Column('size_bytes', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('sha256', sa.String(64), nullable=False, server_default=''),
            sa.Column('notes', sa.Text(), nullable=False, server_default=''),
            sa.Column('created_by_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=True),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        )

def downgrade():
    raise RuntimeError('Automatic downgrade is disabled to prevent accidental evidence and case data loss')
