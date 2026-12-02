# ============================================================
# TradePulse - Database Engine and Session Management
# ============================================================
# Purpose:
# Provide centralized database connectivity and session
# management for all TradePulse application modules.
#
# Current implementation:
# - Portable database URL resolution.
# - SQLAlchemy engine creation.
# - SQLite foreign key enforcement.
# - SQLite connection timeout.
# - Database session factory.
# - Automatic session cleanup.
# - Database connectivity verification.
#
# Future integration:
# - Market data persistence.
# - Trading signal and prediction storage.
# - Risk management and trade history.
# - Alembic database migrations.
# - Optional PostgreSQL support.
# ============================================================

from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine, URL
from sqlalchemy.orm import Session, sessionmaker

from app.database.database_url import (
    get_database_url,
    resolve_database_url,
)


def create_database_engine(database_url: str | URL) -> Engine:
    """Create a SQLAlchemy engine using a portable database URL."""

    url = resolve_database_url(database_url)

    engine_options = {
        "pool_pre_ping": True,
        "echo": False,
        "hide_parameters": True,
    }

    # SQLite-specific connection settings.
    if url.get_backend_name() == "sqlite":
        engine_options["connect_args"] = {
            "check_same_thread": False,
            "timeout": 30,
        }

    engine = create_engine(url, **engine_options)

    # Enforce SQLite foreign key constraints on every connection.
    if url.get_backend_name() == "sqlite":

        @event.listens_for(engine, "connect")
        def configure_sqlite(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()

            try:
                cursor.execute("PRAGMA foreign_keys = ON")
            finally:
                cursor.close()

    return engine


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Return the shared application database engine."""

    return create_database_engine(get_database_url())


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker[Session]:
    """Return the shared database session factory."""

    return sessionmaker(
        bind=get_engine(),
        autoflush=False,
        expire_on_commit=False,
    )


def get_db() -> Generator[Session, None, None]:
    """Provide a database session with automatic cleanup."""

    session = get_session_factory()()

    try:
        yield session

    except Exception:
        session.rollback()
        raise

    finally:
        session.close()


def check_database_connection(engine: Engine) -> bool:
    """Verify that the supplied database engine is accessible."""

    with engine.connect() as connection:
        result = connection.execute(text("SELECT 1")).scalar_one()

    return result == 1
