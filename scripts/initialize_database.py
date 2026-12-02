# ============================================================
# TradePulse - Database Initialization
# ============================================================
#
# Purpose:
# Initialize the persistent TradePulse database using Alembic
# migrations and verify its structure and integrity.
#
# Portability:
# Resolve project paths dynamically so this script works
# on other computers after cloning the GitHub repository.
#
# Safety:
# Never automatically downgrade, delete or reset a database.
# Existing databases requiring schema upgrades must be backed
# up before migrations are applied.
#
# Future integration:
# This script will support local installation, Docker
# deployment and automated CI/CD verification.
# ============================================================

import os
import sys
from pathlib import Path

# Resolve the project directory without hardcoded user paths.

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_PATH = PROJECT_ROOT / "backend"

sys.path.insert(0, str(BACKEND_PATH))

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from alembic.migration import MigrationContext
from alembic.autogenerate import compare_metadata

from sqlalchemy import inspect

from app.core.config import get_settings
from app.database.base import Base
from app.database.database_url import get_database_url
from app.database.model_registry import REGISTERED_MODELS
from app.database.session import create_database_engine


def initialize_database() -> None:
    """Initialize and verify the TradePulse database."""

    print("===== 1. TRADING SAFETY CONFIGURATION =====")

    settings = get_settings()

    if settings.auto_trade_enabled:
        raise RuntimeError("Automatic trading must remain disabled.")

    if settings.live_trading_enabled:
        raise RuntimeError("Real-money trading must remain disabled.")

    print(f"Trading mode: {settings.trading_mode}")
    print("PASS: Automatic trading disabled.")
    print("PASS: Real-money trading disabled.")

    print("\n===== 2. DATABASE CONFIGURATION =====")

    database_url = get_database_url()

    if database_url.get_backend_name() != "sqlite":
        raise RuntimeError(
            "Only SQLite initialization is currently supported."
        )

    if database_url.database in (None, "", ":memory:"):
        raise RuntimeError(
            "A persistent SQLite database is required."
        )

    database_path = Path(database_url.database).resolve()

    database_exists = database_path.exists()

    database_path.parent.mkdir(
        mode=0o700,
        parents=True,
        exist_ok=True,
    )

    # Protect the dedicated TradePulse data directory.
    # Do not change unrelated custom database directories.

    if os.name == "posix":

        default_data_directory = PROJECT_ROOT / "data"

        if (
            not default_data_directory.is_symlink()
            and database_path.parent == default_data_directory
        ):

            default_data_directory.chmod(0o700)

        # Protect existing database files before connecting.

        if database_exists:

            database_path.chmod(0o600)

    print(f"Database engine: {database_url.get_backend_name()}")
    print(f"Database path: {database_path}")
    print(f"Existing database: {database_exists}")

    print("\n===== 3. MIGRATION CONFIGURATION =====")

    migration_config = Config(
        str(PROJECT_ROOT / "alembic.ini")
    )

    migration_scripts = ScriptDirectory.from_config(
        migration_config
    )

    expected_heads = tuple(
        migration_scripts.get_heads()
    )

    if len(expected_heads) != 1:
        raise RuntimeError(
            "Exactly one migration head is required."
        )

    print(f"Expected migration revision: {expected_heads[0]}")

    # Existing databases are never automatically upgraded
    # across schema revisions without a backup procedure.

    if database_exists:

        existing_engine = create_database_engine(
            database_url
        )

        try:
            with existing_engine.connect() as connection:

                current_heads = MigrationContext.configure(
                    connection
                ).get_current_heads()

                if current_heads != expected_heads:
                    raise RuntimeError(
                        "Existing database requires a schema "
                        "upgrade. Back up and inspect it first."
                    )

        finally:
            existing_engine.dispose()

    print("\n===== 4. APPLY DATABASE MIGRATIONS =====")

    command.upgrade(
        migration_config,
        "head",
    )

    # Enforce owner-only database access on POSIX systems.

    if os.name == "posix":

        database_path.chmod(0o600)

        if database_path.stat().st_mode & 0o777 != 0o600:

            raise RuntimeError(
                "Database permission verification failed."
            )

        print("PASS: Database file permissions: 600")

    else:

        print(
            "NOTICE: Unix permission protection is not "
            "available on this operating system."
        )

    print("PASS: Database migrations applied.")

    print("\n===== 5. VERIFY DATABASE STRUCTURE =====")

    engine = create_database_engine(database_url)

    try:

        inspector = inspect(engine)

        expected_tables = {
            model.__table__.name
            for model in REGISTERED_MODELS
        }

        actual_tables = set(
            inspector.get_table_names()
        )

        if actual_tables != (
            expected_tables | {"alembic_version"}
        ):
            raise RuntimeError(
                "Unexpected database table structure."
            )

        total_columns = 0
        total_checks = 0
        total_indexes = 0

        for table_name in sorted(expected_tables):

            columns = len(
                inspector.get_columns(table_name)
            )

            checks = len(
                inspector.get_check_constraints(table_name)
            )

            indexes = len(
                inspector.get_indexes(table_name)
            )

            total_columns += columns
            total_checks += checks
            total_indexes += indexes

            print(
                f"{table_name:<22} "
                f"Columns: {columns:<3} "
                f"Checks: {checks:<3} "
                f"Indexes: {indexes}"
            )

        print(f"\nApplication tables: {len(expected_tables)}")
        print(f"Total columns: {total_columns}")
        print(f"Total check constraints: {total_checks}")
        print(f"Total indexes: {total_indexes}")

        print("\n===== 6. VERIFY MIGRATION AND SCHEMA =====")

        with engine.connect() as connection:

            migration_context = MigrationContext.configure(
                connection,
                opts={
                    "compare_type": True,
                    "compare_server_default": True,
                },
            )

            current_heads = (
                migration_context.get_current_heads()
            )

            if current_heads != expected_heads:
                raise RuntimeError(
                    "Database migration revision mismatch."
                )

            schema_drift = compare_metadata(
                migration_context,
                Base.metadata,
            )

            if schema_drift:
                raise RuntimeError(
                    f"Database schema drift detected: {schema_drift}"
                )

            # Alembic does not reliably detect all CHECK
            # constraint changes, so compare these separately.

            for table_name in expected_tables:

                expected_checks = {
                    constraint.name: str(constraint.sqltext)
                    for constraint in Base.metadata.tables[
                        table_name
                    ].constraints
                    if hasattr(constraint, "sqltext")
                }

                actual_checks = {
                    constraint["name"]: constraint["sqltext"]
                    for constraint in inspector.get_check_constraints(
                        table_name
                    )
                }

                if expected_checks != actual_checks:
                    raise RuntimeError(
                        f"Check constraint mismatch: {table_name}"
                    )

            print(f"Migration revision: {current_heads[0]}")
            print("Schema drift: 0")
            print("PASS: Database schema verified.")

            print("\n===== 7. VERIFY DATABASE INTEGRITY =====")

            integrity = connection.exec_driver_sql(
                "PRAGMA integrity_check"
            ).scalars().all()

            foreign_keys = connection.exec_driver_sql(
                "PRAGMA foreign_keys"
            ).scalar_one()

            violations = connection.exec_driver_sql(
                "PRAGMA foreign_key_check"
            ).all()

            if integrity != ["ok"]:
                raise RuntimeError(
                    f"Database integrity failure: {integrity}"
                )

            if foreign_keys != 1:
                raise RuntimeError(
                    "Foreign key enforcement is disabled."
                )

            if violations:
                raise RuntimeError(
                    "Foreign key violations detected."
                )

            print("SQLite integrity: ok")
            print("Foreign key enforcement: ENABLED")
            print("Foreign key violations: 0")

    finally:

        engine.dispose()

        print("PASS: Database engine disposed.")

    print("\n===== FINAL VERIFICATION =====")

    print("PASS: Persistent database initialized.")
    print("PASS: Migration revision verified.")
    print("PASS: Database schema verified.")
    print("PASS: Database integrity verified.")
    print("PASS: Ready for initial asset registration.")


if __name__ == "__main__":

    original_umask = None

    if os.name == "posix":

        original_umask = os.umask(0o077)

    try:

        initialize_database()

    except Exception as error:

        print(
            f"FAIL: Database initialization: {error}",
            file=sys.stderr,
        )

        sys.exit(1)

    finally:

        if original_umask is not None:

            os.umask(original_umask)
