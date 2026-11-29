"""Create initial SMTII schema.

Revision ID: 0001_initial
Revises:
"""
from alembic import op
from app.db import Base
from app import models  # noqa: F401

revision = '0001_initial'
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    Base.metadata.create_all(bind=op.get_bind())

def downgrade():
    # Destructive schema drops are intentionally disabled; use a reviewed backup/restore plan.
    raise RuntimeError('Automatic downgrade is disabled to prevent accidental evidence and case data loss')
