from collections.abc import AsyncGenerator
import os
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.core.config import get_settings

settings = get_settings()


def _configure_sqlite_pragmas(dbapi_connection: Any, _connection_record: Any) -> None:
    """Enable foreign keys, WAL journaling, and busy timeout on SQLite connections."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.close()


def prepare_async_database_url(database_url: str) -> tuple[str, dict[str, Any]]:
    """Strip asyncpg-incompatible libpq query params (e.g. Neon sslmode) into connect_args."""
    if not database_url.startswith("postgresql+asyncpg://"):
        return database_url, {}

    parts = urlsplit(database_url)
    query_items = parse_qsl(parts.query, keep_blank_values=True)
    connect_args: dict[str, Any] = {}
    filtered_items: list[tuple[str, str]] = []

    for key, val in query_items:
        lower = key.lower()
        if lower == "sslmode":
            if val.lower() in {"require", "verify-ca", "verify-full", "prefer", "allow"}:
                connect_args["ssl"] = "require"
            continue
        if lower == "channel_binding":
            continue
        filtered_items.append((key, val))

    if "-pooler" in (parts.hostname or "") or os.getenv("VERCEL"):
        connect_args.setdefault("statement_cache_size", 0)

    clean_url = urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urlencode(filtered_items), parts.fragment)
    )
    return clean_url, connect_args


def create_db_engine(database_url: str, *, use_pool: bool = True) -> AsyncEngine:
    """Create a configured async SQLAlchemy engine for PostgreSQL or SQLite."""
    is_sqlite = database_url.startswith("sqlite")
    clean_url, pg_connect_args = prepare_async_database_url(database_url)
    kwargs: dict[str, Any] = {
        "echo": settings.DEBUG,
        "future": True,
    }

    if is_sqlite:
        kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}
    elif not use_pool or os.getenv("VERCEL"):
        kwargs["poolclass"] = NullPool
        if pg_connect_args:
            kwargs["connect_args"] = pg_connect_args
    else:
        kwargs.update(
            {
                "pool_pre_ping": True,
                "pool_size": settings.DB_POOL_SIZE,
                "max_overflow": settings.DB_MAX_OVERFLOW,
                "pool_recycle": settings.DB_POOL_RECYCLE,
            }
        )
        if pg_connect_args:
            kwargs["connect_args"] = pg_connect_args

    db_engine = create_async_engine(clean_url, **kwargs)
    if is_sqlite and ":memory:" not in clean_url:
        event.listen(db_engine.sync_engine, "connect", _configure_sqlite_pragmas)
    elif is_sqlite:
        @event.listens_for(db_engine.sync_engine, "connect")
        def _sqlite_memory_fk(dbapi_connection: Any, _connection_record: Any) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return db_engine


engine = create_db_engine(settings.DATABASE_URL)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
