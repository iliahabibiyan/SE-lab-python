import logging
import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://labbank:labbank@localhost:5432/s1_accounts",
)
ALEMBIC_DIR = Path(__file__).resolve().parent.parent / "alembic"

# The size of the pool of connections, written out so that app/admission.py can stay below it (session 11).
# All 15 connections are kept open for good (MAX_OVERFLOW = 0). Before, 5 were kept and 10 more were made when needed
# and closed after one use: under load that was thousands of new connections (3303 in one minute), each of them
# costing the database a new process and a password check.
POOL_SIZE = 15
MAX_OVERFLOW = 0

_is_sqlite = DATABASE_URL.startswith("sqlite")
_connect_args = {"check_same_thread": False} if _is_sqlite else {}
_pool_args = {} if _is_sqlite else {"pool_size": POOL_SIZE, "max_overflow": MAX_OVERFLOW}
# hide_parameters: the text of a database error must not carry the values of the query (national code, password hash)
engine = create_engine(DATABASE_URL, pool_pre_ping=True, hide_parameters=True, connect_args=_connect_args, **_pool_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def alembic_config() -> Config:
    config = Config()
    config.set_main_option("script_location", str(ALEMBIC_DIR))
    return config


def _mark_database_made_before_alembic(connection, config: Config) -> None:
    """Databases made before Alembic listed their applied files in schema_migrations: mark them as migrated."""
    tables = inspect(connection).get_table_names()
    if "alembic_version" in tables or "schema_migrations" not in tables:
        return
    names = [row[0] for row in connection.execute(text("SELECT filename FROM schema_migrations"))]
    if names:
        last = max(int(name.split("_")[0]) for name in names)
        command.stamp(config, f"{last:04d}")


# Alembic writes the title of every revision it runs, and one of them has the word "password" in it: the search of the
# log for secrets (docs/security.md) would find that line. Warnings and errors of Alembic are still written.
logging.getLogger("alembic.runtime.migration").setLevel(logging.WARNING)


def run_migrations(target: Engine | None = None) -> None:
    """Bring the database (default: the application database) to the latest Alembic revision."""
    config = alembic_config()
    with (target or engine).begin() as connection:
        config.attributes["connection"] = connection
        _mark_database_made_before_alembic(connection, config)
        command.upgrade(config, "head")
