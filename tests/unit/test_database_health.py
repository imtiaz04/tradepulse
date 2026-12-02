# ============================================================
# TradePulse - Database Health and Failure Tests
# ============================================================
#
# Purpose:
# Verify healthy and unhealthy database conditions.
#
# Safety:
# Missing, corrupted or incorrectly configured databases
# must never be reported as healthy.
#
# All tests use isolated temporary databases.
# The persistent TradePulse database is not modified.
#
# Future integration:
# CI/CD, operational monitoring and trading safety gates.
# ============================================================

from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.database import health
from app.database.base import Base
from app.database.session import create_database_engine
from app.models.asset import Asset
from app.models.asset_category import AssetCategory


EXPECTED_REVISION = "4a39520ce658"


# ------------------------------------------------------------
# Create an isolated database with representative assets.
# ------------------------------------------------------------

@pytest.fixture
def health_database(tmp_path, monkeypatch):

    database_path = tmp_path / "health_test.db"

    database_url = make_url(
        f"sqlite:///{database_path}"
    )

    engine = create_database_engine(database_url)

    Base.metadata.create_all(engine)

    with engine.begin() as connection:

        connection.exec_driver_sql(
            "CREATE TABLE alembic_version ("
            "version_num VARCHAR(32) NOT NULL PRIMARY KEY)"
        )

        connection.exec_driver_sql(
            "INSERT INTO alembic_version "
            "(version_num) VALUES (?)",
            (EXPECTED_REVISION,),
        )

    with Session(engine) as session:

        with session.begin():

            metal = AssetCategory(
                code="METAL",
                name="Precious Metals",
                is_active=True,
            )

            crypto = AssetCategory(
                code="CRYPTO",
                name="Cryptocurrency",
                is_active=True,
            )

            session.add_all([metal, crypto])

            session.flush()

            session.add_all(
                [
                    Asset(
                        category_id=metal.id,
                        symbol="XAUUSD",
                        name="Gold / US Dollar",
                        exchange="OTC",
                        base_currency="XAU",
                        quote_currency="USD",
                        price_precision=3,
                        quantity_precision=4,
                        is_active=True,
                    ),
                    Asset(
                        category_id=crypto.id,
                        symbol="BTCUSD",
                        name="Bitcoin / US Dollar",
                        exchange="UNASSIGNED",
                        base_currency="BTC",
                        quote_currency="USD",
                        price_precision=2,
                        quantity_precision=8,
                        is_active=True,
                    ),
                ]
            )

    settings = SimpleNamespace(
        supported_assets=["XAUUSD", "BTCUSD"]
    )

    monkeypatch.setattr(
        health,
        "get_settings",
        lambda: settings,
    )

    monkeypatch.setattr(
        health,
        "get_database_url",
        lambda: database_url,
    )

    monkeypatch.setattr(
        health,
        "get_engine",
        lambda: engine,
    )

    try:

        yield SimpleNamespace(
            path=database_path,
            url=database_url,
            engine=engine,
            settings=settings,
        )

    finally:

        engine.dispose()


def execute_sql(database, statement):
    """Modify only the isolated test database."""

    with database.engine.begin() as connection:

        connection.exec_driver_sql(statement)


# ------------------------------------------------------------
# Test 1: Healthy database.
# ------------------------------------------------------------

def test_healthy_database(health_database):

    result = health.check_database_health()

    assert result["status"] == "healthy"
    assert result["database_exists"] is True
    assert result["connection_verified"] is True
    assert result["migration_current"] is True
    assert result["required_tables_present"] is True
    assert result["foreign_keys_enabled"] is True
    assert result["configured_assets_available"] is True
    assert result["configured_asset_count"] == 2
    assert result["available_asset_count"] == 2
    assert result["missing_assets"] == []
    assert result["error_code"] is None


# ------------------------------------------------------------
# Test 2: Missing database.
# ------------------------------------------------------------

def test_missing_database(health_database, monkeypatch):

    missing_path = (
        health_database.path.parent / "missing.db"
    )

    monkeypatch.setattr(
        health,
        "get_database_url",
        lambda: make_url(f"sqlite:///{missing_path}"),
    )

    result = health.check_database_health()

    assert result["status"] == "unhealthy"
    assert result["database_exists"] is False
    assert result["error_code"] == "DATABASE_NOT_FOUND"


# ------------------------------------------------------------
# Test 3: Missing database must never be created.
# ------------------------------------------------------------

def test_health_does_not_create_missing_database(
    health_database,
    monkeypatch,
):

    missing_path = (
        health_database.path.parent / "not_created.db"
    )

    monkeypatch.setattr(
        health,
        "get_database_url",
        lambda: make_url(f"sqlite:///{missing_path}"),
    )

    def forbidden_engine():

        pytest.fail(
            "Engine accessed for a missing database."
        )

    monkeypatch.setattr(
        health,
        "get_engine",
        forbidden_engine,
    )

    result = health.check_database_health()

    assert result["status"] == "unhealthy"
    assert not missing_path.exists()


# ------------------------------------------------------------
# Test 4: Empty database.
# ------------------------------------------------------------

def test_empty_database(
    health_database,
    monkeypatch,
):

    empty_path = (
        health_database.path.parent / "empty.db"
    )

    empty_path.touch()

    url = make_url(f"sqlite:///{empty_path}")

    engine = create_database_engine(url)

    monkeypatch.setattr(
        health,
        "get_database_url",
        lambda: url,
    )

    monkeypatch.setattr(
        health,
        "get_engine",
        lambda: engine,
    )

    try:

        result = health.check_database_health()

        assert result["status"] == "unhealthy"
        assert result["required_tables_present"] is False
        assert result["error_code"] == (
            "REQUIRED_TABLES_MISSING"
        )

    finally:

        engine.dispose()


# ------------------------------------------------------------
# Test 5: Corrupted database.
# ------------------------------------------------------------

def test_corrupted_database(
    health_database,
    monkeypatch,
):

    corrupted_path = (
        health_database.path.parent / "corrupted.db"
    )

    corrupted_path.write_bytes(
        b"This is not a valid SQLite database."
    )

    url = make_url(f"sqlite:///{corrupted_path}")

    engine = create_database_engine(url)

    monkeypatch.setattr(
        health,
        "get_database_url",
        lambda: url,
    )

    monkeypatch.setattr(
        health,
        "get_engine",
        lambda: engine,
    )

    try:

        result = health.check_database_health()

        assert result["status"] == "unhealthy"
        assert result["error_code"] == (
            "DATABASE_HEALTH_CHECK_ERROR"
        )

    finally:

        engine.dispose()


# ------------------------------------------------------------
# Test 6: Missing application table.
# ------------------------------------------------------------

def test_missing_required_table(health_database):

    execute_sql(
        health_database,
        "DROP TABLE market_ticks",
    )

    result = health.check_database_health()

    assert result["status"] == "unhealthy"
    assert result["required_tables_present"] is False
    assert result["error_code"] == (
        "REQUIRED_TABLES_MISSING"
    )


# ------------------------------------------------------------
# Test 7: Outdated migration.
# ------------------------------------------------------------

def test_outdated_migration(health_database):

    execute_sql(
        health_database,
        "UPDATE alembic_version "
        "SET version_num = 'outdated_revision'",
    )

    result = health.check_database_health()

    assert result["status"] == "unhealthy"
    assert result["migration_current"] is False


# ------------------------------------------------------------
# Test 8: Missing configured asset.
# ------------------------------------------------------------

def test_missing_configured_asset(health_database):

    execute_sql(
        health_database,
        "DELETE FROM assets WHERE symbol = 'BTCUSD'",
    )

    result = health.check_database_health()

    assert result["status"] == "unhealthy"
    assert result["configured_assets_available"] is False
    assert result["available_asset_count"] == 1
    assert result["missing_assets"] == ["BTCUSD"]


# ------------------------------------------------------------
# Test 9: Disabled asset.
# ------------------------------------------------------------

def test_disabled_asset(health_database):

    execute_sql(
        health_database,
        "UPDATE assets SET is_active = 0 "
        "WHERE symbol = 'XAUUSD'",
    )

    result = health.check_database_health()

    assert result["status"] == "unhealthy"
    assert result["missing_assets"] == ["XAUUSD"]


# ------------------------------------------------------------
# Test 10: Disabled asset category.
# ------------------------------------------------------------

def test_disabled_asset_category(health_database):

    execute_sql(
        health_database,
        "UPDATE asset_categories SET is_active = 0 "
        "WHERE code = 'METAL'",
    )

    result = health.check_database_health()

    assert result["status"] == "unhealthy"
    assert result["missing_assets"] == ["XAUUSD"]


# ------------------------------------------------------------
# Test 11: Foreign key enforcement disabled.
# ------------------------------------------------------------

def test_foreign_keys_disabled(
    health_database,
    monkeypatch,
):

    # Use an engine without TradePulse's SQLite
    # foreign key configuration.

    unsafe_engine = create_engine(
        health_database.url
    )

    monkeypatch.setattr(
        health,
        "get_engine",
        lambda: unsafe_engine,
    )

    try:

        with unsafe_engine.connect() as connection:

            connection.exec_driver_sql(
                "PRAGMA foreign_keys = OFF"
            )

        result = health.check_database_health()

        assert result["status"] == "unhealthy"
        assert result["foreign_keys_enabled"] is False

    finally:

        unsafe_engine.dispose()


# ------------------------------------------------------------
# Test 12: Database connection failure.
# ------------------------------------------------------------

def test_database_connection_failure(
    health_database,
    monkeypatch,
):

    class UnavailableEngine:

        def connect(self):

            raise ConnectionError(
                "Simulated database connection failure"
            )

    monkeypatch.setattr(
        health,
        "get_engine",
        lambda: UnavailableEngine(),
    )

    result = health.check_database_health()

    assert result["status"] == "unhealthy"
    assert result["connection_verified"] is False
    assert result["error_code"] == (
        "DATABASE_HEALTH_CHECK_ERROR"
    )


# ------------------------------------------------------------
# Test 13: Unsupported database engine.
# ------------------------------------------------------------

def test_unsupported_database(
    health_database,
    monkeypatch,
):

    monkeypatch.setattr(
        health,
        "get_database_url",
        lambda: make_url(
            "postgresql://localhost/tradepulse_test"
        ),
    )

    result = health.check_database_health()

    assert result["status"] == "unhealthy"
    assert result["error_code"] == (
        "UNSUPPORTED_DATABASE"
    )


# ------------------------------------------------------------
# Test 14: Persistent database required.
# ------------------------------------------------------------

def test_in_memory_database_rejected(
    health_database,
    monkeypatch,
):

    monkeypatch.setattr(
        health,
        "get_database_url",
        lambda: make_url("sqlite:///:memory:"),
    )

    result = health.check_database_health()

    assert result["status"] == "unhealthy"
    assert result["error_code"] == (
        "PERSISTENT_DATABASE_REQUIRED"
    )


# ------------------------------------------------------------
# Test 15: Internal exception details must remain private.
# ------------------------------------------------------------

def test_internal_exception_details_hidden(
    health_database,
    monkeypatch,
):

    def failing_engine():

        raise RuntimeError(
            "PRIVATE_TEST_CREDENTIAL_12345"
        )

    monkeypatch.setattr(
        health,
        "get_engine",
        failing_engine,
    )

    result = health.check_database_health()

    assert result["status"] == "unhealthy"
    assert result["error_code"] == (
        "DATABASE_HEALTH_CHECK_ERROR"
    )

    assert "PRIVATE_TEST_CREDENTIAL_12345" not in str(
        result
    )


# ------------------------------------------------------------
# Test 16: Response time measurement.
# ------------------------------------------------------------

def test_health_response_time(health_database):

    result = health.check_database_health()

    assert isinstance(
        result["response_time_ms"],
        (int, float),
    )

    assert result["response_time_ms"] >= 0


# ------------------------------------------------------------
# Test 17: UTC timestamp.
# ------------------------------------------------------------

def test_health_timestamp_is_utc(health_database):

    result = health.check_database_health()

    timestamp = result["timestamp"]

    assert timestamp.endswith("Z")

    parsed = datetime.fromisoformat(timestamp)

    assert parsed.utcoffset() == timedelta(0)


# ------------------------------------------------------------
# Test 18: Additional unconfigured assets.
# ------------------------------------------------------------

def test_additional_asset_does_not_affect_health(
    health_database,
):

    health_database.settings.supported_assets = [
        "XAUUSD"
    ]

    result = health.check_database_health()

    assert result["status"] == "healthy"
    assert result["configured_asset_count"] == 1
    assert result["available_asset_count"] == 1
    assert result["missing_assets"] == []


# ------------------------------------------------------------
# Test 19: Multiple missing assets.
# ------------------------------------------------------------

def test_multiple_missing_assets(health_database):

    health_database.settings.supported_assets = [
        "XAUUSD",
        "BTCUSD",
        "ETHUSD",
        "EURUSD",
    ]

    result = health.check_database_health()

    assert result["status"] == "unhealthy"
    assert result["configured_asset_count"] == 4
    assert result["available_asset_count"] == 2

    assert result["missing_assets"] == [
        "ETHUSD",
        "EURUSD",
    ]
