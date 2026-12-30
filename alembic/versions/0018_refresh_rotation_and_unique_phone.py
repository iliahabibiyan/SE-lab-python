"""refresh tokens work once, and a phone number belongs to one customer

used_refresh_tokens keeps the refresh tokens that were exchanged, so that a second use is seen.
The unique index on the phone number is only made when the database has no shared number yet: an old database with
duplicates must still start (the service refuses new duplicates in any case).

Revision ID: 0018
Revises: 0017
"""

import logging

from alembic import op
from sqlalchemy import text

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None

SHARED_NUMBERS = "SELECT count(*) FROM (SELECT phone_number FROM users GROUP BY phone_number HAVING count(*) > 1) AS d"


def upgrade() -> None:
    op.execute("CREATE TABLE used_refresh_tokens (jti VARCHAR(36) PRIMARY KEY, expires_at TIMESTAMP NOT NULL)")
    if op.get_bind().execute(text(SHARED_NUMBERS)).scalar():
        logging.getLogger("labbank").warning("phone numbers are shared by several users: no unique index was made")
    else:
        op.execute("CREATE UNIQUE INDEX uq_users_phone_number ON users (phone_number)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_users_phone_number")
    op.execute("DROP TABLE used_refresh_tokens")
