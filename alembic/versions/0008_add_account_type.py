"""add account type

Revision ID: 0008
Revises: 0007
"""

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE accounts ADD COLUMN account_type VARCHAR(10) NOT NULL DEFAULT 'CURRENT'
        """
    )


def downgrade() -> None:
    op.execute("ALTER TABLE accounts DROP COLUMN account_type")
