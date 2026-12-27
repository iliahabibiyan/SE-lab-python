import hashlib

from alembic import command
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text

from app.database import ALEMBIC_DIR, alembic_config, run_migrations

# Once a revision is merged it is never edited (a new revision is added instead). After a new revision is merged,
# add its checksum here (command in README, section Database migrations).
FROZEN = {
    "0001": "6737f7440a48fdc471cdac5b99ff75b3fc6eb75b88a1a5909aa48fc2ea2143ba",
    "0002": "56b43a34a280f06f51eab8504aa62cf742c02a226936e3b73a46fd034a42bc0c",
    "0003": "9ae4f5a7fb9d657b6be8b95af4af4eafa459fd9dabe74fa4fca52d80a532e96e",
    "0004": "8dcecc969782f5508cd10b2f2866e7f762087d94c643ee1dc8939e25ca38fb9f",
    "0005": "28dfea362f35477d5f4891da66b0fa8505dbf103e7d2924ca557611238a4646f",
    "0006": "65765c92d4f98d8b7f6034e54d49a24a5650303ee0fee60a64b71e31dfd60be3",
    "0007": "33da77ac74fdb337b335024ec499c7749b39cd9333140823599c5f37807891ac",
    "0008": "116e6c0016c8d9cb3f85dfa084471c0e64f563c9ec6757d59f0f0d3520e557ca",
    "0009": "1acf2b4ad5b866ed3c7c4bc3ae0dcbf3a1278605a125ce6a6c3bd32dfc0e0a14",
    "0010": "0c0e24963cdc5516a8e395434bd7eb93bcca5b7d062d93be79dca43f2c4c81b2",
    "0011": "934300ee488466b5e08d653fba69582a986af97d70a3332508a8d8b628cd3860",
    "0012": "6b229f91cfa13aaf07892b05146b65a2d25af93fe5a222a6746a0e6b4cd891f7",
    "0013": "ab141a64351fbf83c763a66082cc2953ccccab9905649617cffa8f46ea4a9e6d",
    "0014": "8b3e5b58454c6b5b8794017e374b5145de461f35741e82add99286caabc78c69",
    "0015": "12f302ad701f8d19c8baf99bf11340583d609dbe7797594527f7874c7418c707",
    "0016": "c61ac8302f80e4542dfe03f70e6fd4ec6553719049c1d28fd7f29afbaa65a423",
}


def sqlite_engine(tmp_path):
    return create_engine(f"sqlite:///{(tmp_path / 'migrations.db').as_posix()}")


def run(engine, action, *args):
    config = alembic_config()
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        action(config, *args)


def current_revision(engine):
    with engine.connect() as connection:
        return connection.execute(text("SELECT version_num FROM alembic_version")).scalar()


def head():
    return ScriptDirectory.from_config(alembic_config()).get_current_head()


def test_there_is_a_single_head():
    assert len(ScriptDirectory.from_config(alembic_config()).get_heads()) == 1


def test_empty_database_is_migrated_to_head(tmp_path):
    engine = sqlite_engine(tmp_path)
    run_migrations(engine)
    assert current_revision(engine) == head()
    assert {"users", "accounts", "alembic_version"} <= set(inspect(engine).get_table_names())
    user_columns = {column["name"] for column in inspect(engine).get_columns("users")}
    assert {"password_hash", "failed_login_attempts", "locked_until", "role", "token_version"} <= user_columns


def test_running_the_migrations_again_changes_nothing(tmp_path):
    engine = sqlite_engine(tmp_path)
    run_migrations(engine)
    run_migrations(engine)
    assert current_revision(engine) == head()


def test_downgrade_to_base_and_upgrade_again(tmp_path):
    engine = sqlite_engine(tmp_path)
    run_migrations(engine)
    run(engine, command.downgrade, "base")
    assert "users" not in inspect(engine).get_table_names()
    run_migrations(engine)
    assert current_revision(engine) == head()


def test_database_made_before_alembic_is_marked_and_keeps_its_data(tmp_path):
    engine = sqlite_engine(tmp_path)
    run(engine, command.upgrade, "0004")  # the old runner had applied the first four files
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE alembic_version"))
        connection.execute(text("CREATE TABLE schema_migrations (filename VARCHAR(255) PRIMARY KEY)"))
        old_files = (
            "001_create_users.sql",
            "002_add_password_hash.sql",
            "003_add_login_lockout.sql",
            "004_add_user_role.sql",
        )
        for name in old_files:
            connection.execute(text("INSERT INTO schema_migrations (filename) VALUES (:name)"), {"name": name})
        connection.execute(
            text(
                "INSERT INTO users (id, national_code, name, birth_date, phone_number, address, postal_code) "
                "VALUES ('u1', '0013542419', 'Ali', '1995-03-21', '09123456789', 'Tehran', '1593656789')"
            )
        )
    run_migrations(engine)
    assert current_revision(engine) == head()
    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM users")).scalar() == 1
    assert "accounts" in inspect(engine).get_table_names()  # the revisions after 0004 were applied


def test_merged_revisions_are_not_edited():
    for path in sorted((ALEMBIC_DIR / "versions").glob("*.py")):
        revision = path.name.split("_")[0]
        text_of_file = path.read_text(encoding="utf-8").replace("\r\n", "\n").strip()
        digest = hashlib.sha256(text_of_file.encode()).hexdigest()
        if revision in FROZEN:
            assert FROZEN[revision] == digest, f"revision {revision} was edited after merge: add a new revision"
