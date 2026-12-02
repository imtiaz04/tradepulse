# ============================================================
# TradePulse - Database Health and Readiness Service
# ============================================================
#
# Purpose:
# Verify database connectivity, migration revision,
# required tables and configured asset availability.
#
# Safety:
# Never create a missing database during a health check.
# Never expose database credentials or internal exceptions
# in public health responses.
#
# Future integration:
# API health endpoints, monitoring, Docker health checks
# and trading decision safety gates.
#
# Database health does not imply trading readiness.
# ============================================================

from pathlib import Path
from time import perf_counter

from alembic.config import Config
from alembic.script import ScriptDirectory
from alembic.migration import MigrationContext

from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT, get_settings
from app.core.time_utils import utc_now, format_utc_timestamp
from app.database.database_url import get_database_url
from app.database.model_registry import REGISTERED_MODELS
from app.database.session import get_engine
from app.models.asset import Asset
from app.models.asset_category import AssetCategory


def check_database_health() -> dict:
    """Return database health without modifying financial data."""

    started_at = perf_counter()

    result = {
        "status": "unhealthy",
        "database_exists": False,
        "connection_verified": False,
        "migration_current": False,
        "required_tables_present": False,
        "foreign_keys_enabled": False,
        "configured_assets_available": False,
        "configured_asset_count": 0,
        "available_asset_count": 0,
        "missing_assets": [],
        "migration_revision": None,
        "error_code": None,
    }

    try:

        settings = get_settings()
        database_url = get_database_url()

        configured_assets = set(settings.supported_assets)

        result["configured_asset_count"] = len(
            configured_assets
        )

        if database_url.get_backend_name() != "sqlite":

            result["error_code"] = "UNSUPPORTED_DATABASE"

            return result

        if database_url.database in (None, "", ":memory:"):

            result["error_code"] = "PERSISTENT_DATABASE_REQUIRED"

            return result

        database_path = Path(database_url.database)

        if not database_path.is_file():

            result["error_code"] = "DATABASE_NOT_FOUND"

            return result

        result["database_exists"] = True

        engine = get_engine()

        with engine.connect() as connection:

            connection.exec_driver_sql(
                "SELECT 1"
            ).scalar_one()

            result["connection_verified"] = True

            # Check foreign key enforcement for this connection.

            result["foreign_keys_enabled"] = (
                connection.exec_driver_sql(
                    "PRAGMA foreign_keys"
                ).scalar_one() == 1
            )

            # Verify that the database contains required tables.

            expected_tables = {
                model.__table__.name
                for model in REGISTERED_MODELS
            }

            expected_tables.add("alembic_version")

            actual_tables = set(
                inspect(connection).get_table_names()
            )

            result["required_tables_present"] = (
                expected_tables <= actual_tables
            )

            if not result["required_tables_present"]:

                result["error_code"] = "REQUIRED_TABLES_MISSING"

                return result

            # Verify migration revision.

            migration_config = Config(
                str(PROJECT_ROOT / "alembic.ini")
            )

            expected_heads = tuple(
                ScriptDirectory.from_config(
                    migration_config
                ).get_heads()
            )

            current_heads = MigrationContext.configure(
                connection
            ).get_current_heads()

            result["migration_current"] = (
                len(expected_heads) == 1
                and current_heads == expected_heads
            )

            if len(current_heads) == 1:

                result["migration_revision"] = current_heads[0]

        # Verify active assets belonging to active categories.

        with Session(engine) as session:

            available_assets = set(
                session.scalars(
                    select(Asset.symbol)
                    .join(
                        AssetCategory,
                        Asset.category_id == AssetCategory.id,
                    )
                    .where(
                        Asset.is_active.is_(True),
                        AssetCategory.is_active.is_(True),
                        Asset.symbol.in_(configured_assets),
                    )
                ).all()
            )

        missing_assets = sorted(
            configured_assets - available_assets
        )

        result["available_asset_count"] = len(
            available_assets
        )

        result["missing_assets"] = missing_assets

        result["configured_assets_available"] = (
            bool(configured_assets)
            and not missing_assets
        )

        mandatory_checks = (
            result["database_exists"],
            result["connection_verified"],
            result["migration_current"],
            result["required_tables_present"],
            result["foreign_keys_enabled"],
            result["configured_assets_available"],
        )

        if all(mandatory_checks):

            result["status"] = "healthy"

        else:

            result["error_code"] = "DATABASE_CHECK_FAILED"

    except Exception:

        # Do not expose internal exceptions, credentials
        # or database paths through public health responses.

        result["status"] = "unhealthy"
        result["error_code"] = "DATABASE_HEALTH_CHECK_ERROR"

    finally:

        result["response_time_ms"] = round(
            (perf_counter() - started_at) * 1000,
            3,
        )

        result["timestamp"] = format_utc_timestamp(
            utc_now()
        )

    return result
