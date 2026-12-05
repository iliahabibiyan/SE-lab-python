"""create the outbox

Revision ID: 0012
Revises: 0011
"""

from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE outbox (
            event_id VARCHAR(36) PRIMARY KEY,
            routing_key VARCHAR(100) NOT NULL,
            payload TEXT NOT NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            published_at TIMESTAMP
        )
        """
    )
    op.execute("CREATE INDEX idx_outbox_waiting ON outbox (published_at, created_at)")


def downgrade() -> None:
    op.execute("DROP TABLE outbox")
