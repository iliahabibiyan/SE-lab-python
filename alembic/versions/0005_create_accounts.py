"""create accounts

Revision ID: 0005
Revises: 0004
"""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS accounts (
            id           VARCHAR(36) PRIMARY KEY,
            user_id      VARCHAR(36) NOT NULL REFERENCES users (id),
            sheba_number VARCHAR(26) NOT NULL UNIQUE,
            status       VARCHAR(10) NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'INACTIVE', 'BLOCKED'))
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE accounts")
