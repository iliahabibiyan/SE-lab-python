"""the queues: rows that S2 refuses for good, and publishing without an open transaction

s2_pending: a request that S2 refuses (400, 409, 422) is not repeated for ever; it is marked with its error.
outbox: the relay claims rows, so that no transaction stays open while it talks to RabbitMQ.

Revision ID: 0017
Revises: 0016
"""

from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE s2_pending ADD COLUMN failed_at TIMESTAMP")
    op.execute("ALTER TABLE s2_pending ADD COLUMN last_error TEXT")
    op.execute("ALTER TABLE outbox ADD COLUMN claimed_until TIMESTAMP")


def downgrade() -> None:
    op.execute("ALTER TABLE outbox DROP COLUMN claimed_until")
    op.execute("ALTER TABLE s2_pending DROP COLUMN last_error")
    op.execute("ALTER TABLE s2_pending DROP COLUMN failed_at")
