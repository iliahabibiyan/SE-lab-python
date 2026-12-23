"""what S2 does not know yet

A call to S2 that fails was forgotten. Now the change and a row here are saved by one commit, and the row is removed
only when S2 has answered.

Revision ID: 0015
Revises: 0014
"""

from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE s2_pending (
            account_id VARCHAR(36) PRIMARY KEY,
            send_create BOOLEAN NOT NULL,
            version INTEGER NOT NULL,
            attempts INTEGER NOT NULL,
            next_attempt_at TIMESTAMP NOT NULL,
            correlation_id TEXT
        )
        """
    )
    op.execute("CREATE INDEX idx_s2_pending_due ON s2_pending (next_attempt_at)")


def downgrade() -> None:
    op.execute("DROP TABLE s2_pending")
