"""add password hash

Revision ID: 0002
Revises: 0001
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE users ADD COLUMN password_hash VARCHAR(255)
        """
    )


def downgrade() -> None:
    op.execute("ALTER TABLE users DROP COLUMN password_hash")
