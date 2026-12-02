import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import event, pool
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import Settings, build_async_db_url_and_connect_args
from app.db.base import Base
import app.db.models  # noqa: F401 - register all SQLAlchemy models

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _resolve_db_config() -> tuple[str, dict[str, object]]:
    # Re-read Settings at migration runtime so programmatic/test env overrides apply
    # without passing URLs through ConfigParser (% interpolation hazard).
    active_settings = Settings()
    return build_async_db_url_and_connect_args(
        active_settings.database_url,
        database_ssl=active_settings.database_ssl,
    )


def run_migrations_offline() -> None:
    clean_url, _ = _resolve_db_config()
    context.configure(
        url=clean_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=clean_url.startswith("sqlite"),
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_as_batch=connection.dialect.name == "sqlite",
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    clean_url, connect_args = _resolve_db_config()
    engine_kwargs: dict[str, object] = {"poolclass": pool.NullPool}
    if connect_args:
        engine_kwargs["connect_args"] = connect_args

    connectable = create_async_engine(clean_url, **engine_kwargs)
    if clean_url.startswith("sqlite"):
        @event.listens_for(connectable.sync_engine, "connect")
        def _fk_pragma(dbapi_connection, _record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
