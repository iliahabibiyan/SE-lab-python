from alembic import context

config = context.config


def run_migrations_online() -> None:
    connection = config.attributes.get("connection")
    if connection is not None:  # started by the application or by a test: use its connection
        context.configure(connection=connection)
        with context.begin_transaction():
            context.run_migrations()
        return
    from app.database import engine  # started with the `alembic` command

    with engine.begin() as connection:
        context.configure(connection=connection)
        with context.begin_transaction():
            context.run_migrations()


run_migrations_online()
