# ============================================================
# TradePulse - Portable Database URL Configuration
# ============================================================
# Purpose:
# Resolve database paths independently of the directory
# from which the TradePulse application is launched.
#
# Current implementation:
# - Supports relative and absolute SQLite database paths.
# - Preserves SQLite in-memory databases for testing.
# - Preserves non-SQLite database URLs.
#
# Future integration:
# - SQLAlchemy engine and session management.
# - Alembic database migrations.
# - Market data and trading history storage.
# - Optional PostgreSQL database support.
# ============================================================

from pathlib import Path

from sqlalchemy.engine import URL, make_url

from app.core.config import PROJECT_ROOT, get_settings


def resolve_database_url(database_url: str | URL) -> URL:
    """Resolve relative SQLite paths against the project root."""

    url = make_url(database_url)

    # Preserve non-SQLite URLs for future database providers.
    if url.get_backend_name() != "sqlite":
        return url

    database = url.database

    # Preserve SQLite in-memory databases for automated tests.
    if database in (None, "", ":memory:"):
        return url

    # SQLite URI connections require separate path handling.
    # Reject them until explicit support is implemented.
    if database.startswith("file:"):
        raise ValueError(
            "SQLite file URI connections are not yet supported."
        )

    database_path = Path(database).expanduser()

    # Resolve relative paths against the TradePulse project,
    # rather than the current working directory.
    if not database_path.is_absolute():
        database_path = PROJECT_ROOT / database_path

    database_path = database_path.resolve()

    # Preserve the original SQLAlchemy URL options.
    return url.set(database=str(database_path))


def get_database_url() -> URL:
    """Return the resolved database URL from application settings."""

    settings = get_settings()

    return resolve_database_url(settings.database_url)
