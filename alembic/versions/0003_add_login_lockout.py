"""add login lockout

Revision ID: 0003
Revises: 0002
"""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE users ADD COLUMN failed_login_attempts INTEGER NOT NULL DEFAULT 0
        """
    )
    op.execute(
        """
        ALTER TABLE users ADD COLUMN locked_until TIMESTAMP
        """
    )


def downgrade() -> None:
    op.execute("ALTER TABLE users DROP COLUMN failed_login_attempts")
    op.execute("ALTER TABLE users DROP COLUMN locked_until")
