from alembic import op

revision = "0099"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE users DROP CONSTRAINT users_national_code_key")


def downgrade() -> None:
    pass
