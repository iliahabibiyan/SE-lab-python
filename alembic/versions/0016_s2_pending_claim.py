"""one sender to S2 per account

S2 has no version number in its contract, so an older status must not be sent after a newer one. Whoever sends for an
account now claims its row in s2_pending first.

Revision ID: 0016
Revises: 0015
"""

from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE s2_pending ADD COLUMN claimed_until TIMESTAMP")


def downgrade() -> None:
    op.execute("ALTER TABLE s2_pending DROP COLUMN claimed_until")
