"""three roles with one admin, and the audit log

MANAGER and OFFICER could do exactly the same, so MANAGER becomes OFFICER. There is only one ADMIN from now on: if a
database has several, the oldest stays (the ids are ordered by time) and the others become OFFICER.

Revision ID: 0013
Revises: 0012
"""

from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE users SET role = 'OFFICER' WHERE role = 'MANAGER'")
    op.execute(
        """
        UPDATE users SET role = 'OFFICER'
        WHERE role = 'ADMIN' AND id <> (SELECT min(id) FROM users WHERE role = 'ADMIN')
        """
    )
    op.execute("CREATE UNIQUE INDEX uq_users_one_admin ON users (role) WHERE role = 'ADMIN'")
    op.execute(
        """
        CREATE TABLE audit_log (
            id VARCHAR(36) PRIMARY KEY,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            actor_id VARCHAR(36) NOT NULL,
            action VARCHAR(40) NOT NULL,
            target_id VARCHAR(36) NOT NULL,
            old_value TEXT NOT NULL,
            new_value TEXT NOT NULL,
            reason VARCHAR(255)
        )
        """
    )
    op.execute("CREATE INDEX idx_audit_log_target ON audit_log (target_id, created_at)")


def downgrade() -> None:
    op.execute("DROP TABLE audit_log")
    op.execute("DROP INDEX uq_users_one_admin")
