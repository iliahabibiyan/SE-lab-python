"""add account currency

Revision ID: 0011
Revises: 0010
"""

from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE accounts ADD COLUMN currency VARCHAR(3) NOT NULL DEFAULT 'IRR'")


def downgrade() -> None:
    op.execute("ALTER TABLE accounts DROP COLUMN currency")
