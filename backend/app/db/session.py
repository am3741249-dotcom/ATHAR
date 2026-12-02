from collections.abc import AsyncGenerator

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import build_async_db_url_and_connect_args, settings


def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def build_async_engine_kwargs(
    database_url: str,
    *,
    database_ssl: bool | None = None,
) -> tuple[str, dict[str, object]]:
    """Return normalized async DB URL and engine kwargs tailored to SQLite or PostgreSQL."""
    clean_url, connect_args = build_async_db_url_and_connect_args(
        database_url,
        database_ssl=database_ssl,
    )
    is_sqlite = clean_url.startswith("sqlite")
    kwargs: dict[str, object] = {}
    if connect_args:
        kwargs["connect_args"] = connect_args
    if is_sqlite:
        kwargs["poolclass"] = NullPool
    else:
        kwargs["pool_pre_ping"] = True
    return clean_url, kwargs


def create_engine_and_sessionmaker(
    database_url: str,
    *,
    database_ssl: bool | None = None,
):
    clean_url, kwargs = build_async_engine_kwargs(database_url, database_ssl=database_ssl)
    engine = create_async_engine(clean_url, echo=False, future=True, **kwargs)
    if clean_url.startswith("sqlite"):
        event.listen(engine.sync_engine, "connect", _enable_sqlite_foreign_keys)

    session_maker = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    return engine, session_maker


engine, AsyncSessionLocal = create_engine_and_sessionmaker(
    settings.database_url,
    database_ssl=settings.database_ssl,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session
