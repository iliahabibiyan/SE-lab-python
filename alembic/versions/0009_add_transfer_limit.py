"""add transfer limit

Revision ID: 0009
Revises: 0008
"""

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE accounts ADD COLUMN transfer_limit BIGINT NOT NULL DEFAULT 50000000")


def downgrade() -> None:
    op.execute("ALTER TABLE accounts DROP COLUMN transfer_limit")
