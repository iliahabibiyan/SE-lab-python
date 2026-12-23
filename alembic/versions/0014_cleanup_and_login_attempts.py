"""age of the idempotency keys, and failed logins of unknown national codes

The keys were never removed; with their age they can be. Failed logins with a national code that has no user are
counted too, so that a locked login does not tell that the code is registered.

Revision ID: 0014
Revises: 0013
"""

from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # SQLite can not add a column with a default like CURRENT_TIMESTAMP: add it empty, then fill the old rows
    op.execute("ALTER TABLE idempotency_keys ADD COLUMN created_at TIMESTAMP")
    op.execute("UPDATE idempotency_keys SET created_at = CURRENT_TIMESTAMP")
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
    op.execute("ALTER TABLE idempotency_keys DROP COLUMN created_at")
