# ============================================================
# TradePulse - Alembic Migration Environment
# ============================================================
# Purpose:
# Connect Alembic migrations to the existing TradePulse
# database configuration, engine and ORM metadata.
#
# Current implementation:
# - Portable database URL resolution.
# - Centralized SQLAlchemy engine configuration.
# - Online and offline migration support.
# - SQLite-compatible batch migrations.
# - Database connection cleanup.
#
# Future integration:
# - Asset and market data tables.
# - Trading signals and AI predictions.
# - Risk assessments and trading history.
# - Optional PostgreSQL database support.
# ============================================================

from alembic import context

from app.database.base import Base
from app.database.database_url import get_database_url
from app.database.session import create_database_engine


# All TradePulse ORM models will share this metadata.
# Model modules must be imported here when introduced
# so Alembic can discover their table definitions.

# Import the central registry so every implemented database
# model is registered before Alembic inspects the metadata.

from app.database.model_registry import REGISTERED_MODELS

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Generate migration SQL without a database connection."""

    database_url = get_database_url()

    context.configure(
        url=database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        render_as_batch=(
            database_url.get_backend_name() == "sqlite"
        ),
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Execute migrations using a live database connection."""

    database_url = get_database_url()

    # Reuse the application's database engine configuration.
    # Create a dedicated engine for this migration process.

    engine = create_database_engine(database_url)

    try:
        with engine.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
                render_as_batch=(
                    database_url.get_backend_name() == "sqlite"
                ),
            )

            with context.begin_transaction():
                context.run_migrations()

    finally:
        engine.dispose()


# Alembic selects online or offline mode based on the
# migration command supplied by the operator.

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
