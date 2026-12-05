"""Alembic environment: migrations run against the database in cited.config."""

from logging.config import fileConfig

from alembic import context

from cited.config import get_settings
from cited.db import get_engine

if context.config.config_file_name is not None:
    # Keep loggers created before migrations run (the tests migrate in-process).
    fileConfig(context.config.config_file_name, disable_existing_loggers=False)


def run_migrations_offline() -> None:
    context.configure(url=get_settings().database_url, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    with get_engine().connect() as connection:
        context.configure(connection=connection)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
