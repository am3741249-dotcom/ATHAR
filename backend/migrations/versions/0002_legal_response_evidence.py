"""Add evidence linkage for legal request responses."""
from alembic import op
import sqlalchemy as sa

revision = '0002_legal_response_evidence'
down_revision = '0001_initial'
branch_labels = None
depends_on = None

def upgrade():
    # The bootstrap migration creates metadata from the model registry on fresh installs.
    # Older databases that already stamped 0001 need this additive column.
    columns = {col['name'] for col in sa.inspect(op.get_bind()).get_columns('legal_requests')}
    if 'response_evidence_id' not in columns:
        op.add_column('legal_requests', sa.Column('response_evidence_id', sa.Integer(),
            sa.ForeignKey('evidence.id', name='fk_legal_response_evidence'), nullable=True))

def downgrade():
    raise RuntimeError('Downgrade is disabled to protect investigation records.')
