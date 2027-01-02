from collections.abc import AsyncIterator
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from backend.app.core.config import Settings, get_settings
from backend.app.db.models import Base
from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


def _prepare_asyncpg_dsn(raw_url: str, use_pgbouncer: bool) -> tuple[str, dict[str, object]]:
    parsed = urlparse(raw_url)
    query_pairs = dict(parse_qsl(parsed.query, keep_blank_values=True))
    connect_args: dict[str, object] = {}

    sslmode = query_pairs.pop("sslmode", "").lower()
    host = (parsed.hostname or "").lower()
    if sslmode in {"require", "verify-ca", "verify-full"} or (
        not sslmode and "supabase." in host
    ):
        connect_args["ssl"] = "require"

    if use_pgbouncer or parsed.port == 6543:
        # Disable both asyncpg and SQLAlchemy prepared statement caches on PgBouncer/Transaction poolers.
        connect_args["statement_cache_size"] = 0
        connect_args["prepared_statement_cache_size"] = 0

    clean_query = urlencode(query_pairs)
    clean_url = urlunparse(parsed._replace(query=clean_query))
    return clean_url, connect_args


def build_async_engine(settings: Settings | None = None) -> AsyncEngine:
    cfg = settings or get_settings()
    if cfg.database_url.startswith("sqlite"):
        engine = create_async_engine(
            cfg.database_url,
            echo=False,
            pool_pre_ping=True,
            connect_args={"timeout": 30},
        )

        @event.listens_for(engine.sync_engine, "connect")
        def _enable_sqlite_wal(dbapi_conn, _conn_record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=5000")
            cursor.close()

        return engine

    dsn, connect_args = _prepare_asyncpg_dsn(cfg.database_url, cfg.use_pgbouncer)
    return create_async_engine(
        dsn,
        echo=False,
        pool_size=cfg.db_pool_size,
        max_overflow=cfg.db_max_overflow,
        pool_timeout=cfg.db_pool_timeout,
        pool_pre_ping=True,
        pool_recycle=1800,
        connect_args=connect_args,
    )


def build_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


class DatabaseManager:
    def __init__(self, settings: Settings | None = None) -> None:
        self.engine = build_async_engine(settings)
        self.session_factory = build_session_factory(self.engine)

    async def create_tables(self) -> None:
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def dispose(self) -> None:
        await self.engine.dispose()

    async def session(self) -> AsyncIterator[AsyncSession]:
        async with self.session_factory() as session:
            yield session
