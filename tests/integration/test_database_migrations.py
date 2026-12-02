# ============================================================
# TradePulse - Automated Database Migration Tests
# ============================================================
#
# Purpose:
# Verify that Alembic migrations create a reliable database
# structure consistent with TradePulse's SQLAlchemy models.
#
# Safety:
# All migration operations use disposable test databases.
# The actual TradePulse database is never used.
#
# Future integration:
# These tests will run automatically in the CI/CD pipeline
# whenever database models or migrations are modified.
# ============================================================

import os
import sys
import subprocess

from pathlib import Path

import pytest

from sqlalchemy import inspect, select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from alembic.migration import MigrationContext
from alembic.autogenerate import compare_metadata

from app.database.base import Base
from app.database.model_registry import REGISTERED_MODELS
from app.database.session import create_database_engine

from app.models.asset_category import AssetCategory
from app.models.asset import Asset
from app.models.market_tick import MarketTick
from app.models.market_candle import MarketCandle


# ------------------------------------------------------------
# Migration configuration.
# ------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

EXPECTED_REVISION = "4a39520ce658"

EXPECTED_TABLES = {
    "asset_categories",
    "assets",
    "market_ticks",
    "market_candles",
}


# ------------------------------------------------------------
# Execute Alembic using an explicitly isolated database URL.
# ------------------------------------------------------------

def run_migration(database_path, *arguments):

    database_path = database_path.resolve()

    assert database_path != (
        PROJECT_ROOT / "data" / "tradepulse.db"
    ).resolve()

    environment = os.environ.copy()

    environment["DATABASE_URL"] = (
        f"sqlite:///{database_path}"
    )

    environment["PYTHONPATH"] = str(
        PROJECT_ROOT / "backend"
    )

    # Verify the effective database target before migration.

    subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys; "
                "from pathlib import Path; "
                "from app.database.database_url "
                "import get_database_url; "
                "url = get_database_url(); "
                "assert url.get_backend_name() == 'sqlite'; "
                "assert Path(url.database).resolve() "
                "== Path(sys.argv[1]).resolve()"
            ),
            str(database_path),
        ],
        cwd=PROJECT_ROOT,
        env=environment,
        check=True,
        capture_output=True,
        text=True,
    )

    subprocess.run(
        [
            sys.executable,
            "-m",
            "alembic",
            *arguments,
        ],
        cwd=PROJECT_ROOT,
        env=environment,
        check=True,
        capture_output=True,
        text=True,
    )


# ------------------------------------------------------------
# Create a fresh migrated database for each test.
# ------------------------------------------------------------

@pytest.fixture
def migrated_database(tmp_path):

    database_path = tmp_path / "migration_test.db"

    run_migration(
        database_path,
        "upgrade",
        "head",
    )

    engine = create_database_engine(
        f"sqlite:///{database_path}"
    )

    try:

        yield database_path, engine

    finally:

        engine.dispose()


# ------------------------------------------------------------
# Insert synthetic financial records for migration testing.
# These values are not live prices or trading recommendations.
# ------------------------------------------------------------

def insert_sample_records(engine):

    with Session(engine) as session:

        category = AssetCategory(
            code="METAL",
            name="Precious Metals",
        )

        session.add(category)
        session.flush()

        asset = Asset(
            category_id=category.id,
            symbol="XAUUSD",
            name="Gold / US Dollar",
            exchange="OTC",
            base_currency="XAU",
            quote_currency="USD",
            price_precision=3,
            quantity_precision=4,
        )

        session.add(asset)
        session.flush()

        timestamp = 1_800_000_000_000_000

        tick = MarketTick(
            asset_id=asset.id,
            provider="TEST_PROVIDER",
            provider_symbol="XAUUSD",
            provider_tick_id="TEST-001",
            bid_price=4250120,
            ask_price=4250150,
            last_price=4250135,
            price_precision=3,
            quantity_precision=4,
            event_timestamp=timestamp,
            received_timestamp=timestamp + 100_000,
        )

        candle = MarketCandle(
            asset_id=asset.id,
            provider="TEST_PROVIDER",
            provider_symbol="XAUUSD",
            timeframe_seconds=60,
            price_basis="MID",
            open_price=4250100,
            high_price=4253200,
            low_price=4248500,
            close_price=4252800,
            volume_type="UNKNOWN",
            price_precision=3,
            quantity_precision=4,
            open_timestamp=timestamp,
            end_timestamp=timestamp + 60_000_000,
            received_timestamp=timestamp + 60_100_000,
            is_closed=True,
        )

        session.add_all([tick, candle])

        session.commit()


# ------------------------------------------------------------
# Test 1: Initial database upgrade.
# ------------------------------------------------------------

def test_initial_upgrade(migrated_database):

    database_path, engine = migrated_database

    assert database_path.is_file()

    assert set(
        inspect(engine).get_table_names()
    ) == EXPECTED_TABLES | {"alembic_version"}


# ------------------------------------------------------------
# Test 2: Migration revision tracking.
# ------------------------------------------------------------

def test_migration_revision(migrated_database):

    _, engine = migrated_database

    with engine.connect() as connection:

        context = MigrationContext.configure(connection)

        assert context.get_current_heads() == (
            EXPECTED_REVISION,
        )


# ------------------------------------------------------------
# Test 3: Compare migrated schema with model-generated schema.
# ------------------------------------------------------------

def test_migrated_schema_structure(migrated_database):

    _, engine = migrated_database

    reference_engine = create_database_engine(
        "sqlite:///:memory:"
    )

    try:

        Base.metadata.create_all(reference_engine)

        expected = inspect(reference_engine)
        actual = inspect(engine)

        for table in EXPECTED_TABLES:

            expected_columns = [
                (
                    column["name"],
                    str(column["type"]),
                    column["nullable"],
                    column.get("default"),
                    column.get("primary_key"),
                )
                for column in expected.get_columns(table)
            ]

            actual_columns = [
                (
                    column["name"],
                    str(column["type"]),
                    column["nullable"],
                    column.get("default"),
                    column.get("primary_key"),
                )
                for column in actual.get_columns(table)
            ]

            assert actual_columns == expected_columns

            assert actual.get_pk_constraint(table) == (
                expected.get_pk_constraint(table)
            )

            for method in (
                "get_check_constraints",
                "get_foreign_keys",
                "get_unique_constraints",
                "get_indexes",
            ):

                expected_objects = sorted(
                    getattr(expected, method)(table),
                    key=lambda item: item["name"] or "",
                )

                actual_objects = sorted(
                    getattr(actual, method)(table),
                    key=lambda item: item["name"] or "",
                )

                assert actual_objects == expected_objects

    finally:

        reference_engine.dispose()


# ------------------------------------------------------------
# Test 4: Detect unexpected database schema changes.
# ------------------------------------------------------------

def test_no_schema_drift(migrated_database):

    _, engine = migrated_database

    with engine.connect() as connection:

        context = MigrationContext.configure(
            connection,
            opts={
                "compare_type": True,
                "compare_server_default": True,
            },
        )

        assert compare_metadata(
            context,
            Base.metadata,
        ) == []


# ------------------------------------------------------------
# Test 5: Database integrity.
# ------------------------------------------------------------

def test_database_integrity(migrated_database):

    _, engine = migrated_database

    with engine.connect() as connection:

        assert connection.exec_driver_sql(
            "PRAGMA integrity_check"
        ).scalar_one() == "ok"

        assert connection.exec_driver_sql(
            "PRAGMA foreign_keys"
        ).scalar_one() == 1

        assert connection.exec_driver_sql(
            "PRAGMA foreign_key_check"
        ).all() == []


# ------------------------------------------------------------
# Test 6: Repeated upgrade must remain safe.
# ------------------------------------------------------------

def test_repeated_upgrade(migrated_database):

    database_path, engine = migrated_database

    run_migration(
        database_path,
        "upgrade",
        "head",
    )

    assert set(
        inspect(engine).get_table_names()
    ) == EXPECTED_TABLES | {"alembic_version"}

    with engine.connect() as connection:

        assert MigrationContext.configure(
            connection
        ).get_current_heads() == (EXPECTED_REVISION,)


# ------------------------------------------------------------
# Test 7: Invalid foreign keys must be rejected.
# ------------------------------------------------------------

def test_foreign_key_enforcement(migrated_database):

    _, engine = migrated_database

    with Session(engine) as session:

        asset = Asset(
            category_id=999999,
            symbol="INVALID",
            name="Invalid Asset",
            exchange="TEST",
            price_precision=3,
            quantity_precision=4,
        )

        session.add(asset)

        with pytest.raises(
            IntegrityError,
            match="FOREIGN KEY constraint failed",
        ):

            session.commit()

        session.rollback()


# ------------------------------------------------------------
# Test 8: Invalid financial records must be rejected.
# ------------------------------------------------------------

def test_financial_constraint_enforcement(migrated_database):

    _, engine = migrated_database

    insert_sample_records(engine)

    with Session(engine) as session:

        candle = session.scalar(
            select(MarketCandle)
        )

        # Invalid high price below the candle's open price.

        candle.high_price = candle.open_price - 1

        with pytest.raises(
            IntegrityError,
            match="CHECK constraint failed",
        ):

            session.commit()

        session.rollback()


# ------------------------------------------------------------
# Test 9: Complete migration lifecycle.
# Downgrade is destructive and only permitted on test data.
# ------------------------------------------------------------

def test_downgrade_and_reupgrade(migrated_database):

    database_path, engine = migrated_database

    insert_sample_records(engine)

    engine.dispose()

    run_migration(
        database_path,
        "downgrade",
        "base",
    )

    assert set(
        inspect(engine).get_table_names()
    ) <= {"alembic_version"}

    with engine.connect() as connection:

        assert MigrationContext.configure(
            connection
        ).get_current_heads() == ()

    engine.dispose()

    run_migration(
        database_path,
        "upgrade",
        "head",
    )

    assert set(
        inspect(engine).get_table_names()
    ) == EXPECTED_TABLES | {"alembic_version"}

    with Session(engine) as session:

        for model in REGISTERED_MODELS:

            assert session.scalar(
                select(func.count()).select_from(model)
            ) == 0

    insert_sample_records(engine)

    with Session(engine) as session:

        for model in REGISTERED_MODELS:

            assert session.scalar(
                select(func.count()).select_from(model)
            ) == 1

    with engine.connect() as connection:

        assert MigrationContext.configure(
            connection
        ).get_current_heads() == (EXPECTED_REVISION,)

        assert connection.exec_driver_sql(
            "PRAGMA integrity_check"
        ).scalar_one() == "ok"


# ------------------------------------------------------------
# Test 10: Exact financial data must survive reopening
# and repeated non-destructive database upgrades.
# ------------------------------------------------------------

def test_financial_data_persistence(migrated_database):

    database_path, engine = migrated_database

    insert_sample_records(engine)

    engine.dispose()

    run_migration(
        database_path,
        "upgrade",
        "head",
    )

    with Session(engine) as session:

        tick = session.scalar(
            select(MarketTick)
        )

        candle = session.scalar(
            select(MarketCandle)
        )

        assert tick.last_price == 4250135

        assert tick.price_precision == 3

        assert candle.close_price == 4252800

        assert candle.is_closed is True

        for model in REGISTERED_MODELS:

            assert session.scalar(
                select(func.count()).select_from(model)
            ) == 1


# ------------------------------------------------------------
# Asset lifecycle constraints.
# Use raw SQL to verify database-level protection independently
# of SQLAlchemy's Python input validation.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "table,column,value",
    [
        ("assets", "created_at", 100.5),
        ("assets", "created_at", -62135596800000001),
        ("assets", "created_at", 253402300800000000),
        ("assets", "updated_at", 100.5),
        ("assets", "updated_at", -62135596800000001),
        ("assets", "updated_at", 253402300800000000),
        ("assets", "is_active", -1),
        ("assets", "is_active", 2),
        ("assets", "is_active", 0.5),
        ("asset_categories", "is_active", -1),
        ("asset_categories", "is_active", 2),
        ("asset_categories", "is_active", 0.5),
    ],
)
def test_asset_lifecycle_constraints(
    migrated_database,
    table,
    column,
    value,
):
    _, engine = migrated_database

    insert_sample_records(engine)

    with engine.connect() as connection:

        with pytest.raises(
            IntegrityError,
            match="CHECK constraint failed",
        ):
            connection.exec_driver_sql(
                f"UPDATE {table} SET {column} = ?",
                (value,),
            )

        connection.rollback()


# Verify valid timestamp boundary values remain supported.

@pytest.mark.parametrize(
    "timestamp",
    [
        -62135596800000000,
        0,
        253402300799999999,
    ],
)
def test_asset_timestamp_valid_boundaries(
    migrated_database,
    timestamp,
):
    _, engine = migrated_database

    insert_sample_records(engine)

    with engine.begin() as connection:

        connection.exec_driver_sql(
            "UPDATE assets "
            "SET created_at = ?, updated_at = ?",
            (timestamp, timestamp),
        )

        result = connection.exec_driver_sql(
            "SELECT created_at, updated_at FROM assets"
        ).one()

        assert tuple(result) == (timestamp, timestamp)


# Verify both valid Boolean states remain supported.

@pytest.mark.parametrize("active_status", [0, 1])
def test_asset_valid_active_status(
    migrated_database,
    active_status,
):
    _, engine = migrated_database

    insert_sample_records(engine)

    with engine.begin() as connection:

        for table in ("assets", "asset_categories"):

            connection.exec_driver_sql(
                f"UPDATE {table} SET is_active = ?",
                (active_status,),
            )

            result = connection.exec_driver_sql(
                f"SELECT is_active FROM {table}"
            ).scalar_one()

            assert result == active_status
