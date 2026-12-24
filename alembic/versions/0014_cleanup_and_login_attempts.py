"""failed logins of unknown national codes

Failed logins with a national code that has no user are counted too, so that a locked login does not tell that the
code is registered. (The age of the idempotency keys, needed to remove old ones, is there since 0010.)

Revision ID: 0014
Revises: 0013
"""

from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE login_attempts (
            code_hash VARCHAR(64) PRIMARY KEY,
            failed_attempts INTEGER NOT NULL,
            locked_until TIMESTAMP,
            updated_at TIMESTAMP NOT NULL
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE login_attempts")
