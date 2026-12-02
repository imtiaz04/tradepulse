# ============================================================
# TradePulse - Asset Timestamp Integration Tests
# ============================================================
# Purpose:
# Verify exact UTC integer timestamp storage, automatic
# timestamp generation, modification and persistence.
#
# Safety:
# Tests use isolated temporary SQLite databases.
# The actual TradePulse application database is not modified.
#
# Future integration:
# Market data timestamps, trading signals, prediction records,
# manual trading history and financial audit records.
# ============================================================

from datetime import timezone

import pytest

from sqlalchemy import BigInteger, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.time_utils import (
    epoch_microseconds_to_datetime,
    datetime_to_epoch_microseconds,
    utc_now_microseconds,
)

from app.database.base import Base
from app.database.session import create_database_engine
from app.models.asset_category import AssetCategory
from app.models.asset import Asset


# ------------------------------------------------------------
# Create an isolated temporary database for each test.
# ------------------------------------------------------------

@pytest.fixture
def database(tmp_path):

    database_path = tmp_path / "asset_timestamps.db"

    engine = create_database_engine(
        f"sqlite:///{database_path}"
    )

    Base.metadata.create_all(
        engine,
        tables=[
            AssetCategory.__table__,
            Asset.__table__,
        ],
    )

    try:
        with Session(engine) as session:
            yield session
    finally:
        engine.dispose()


# ------------------------------------------------------------
# Create a sample financial instrument.
# ------------------------------------------------------------

@pytest.fixture
def asset(database):

    category = AssetCategory(
        code="METAL",
        name="Precious Metals",
    )

    database.add(category)
    database.flush()

    instrument = Asset(
        category_id=category.id,
        symbol="XAUUSD",
        name="Gold / US Dollar",
        exchange="OTC",
        base_currency="XAU",
        quote_currency="USD",
        price_precision=3,
        quantity_precision=4,
    )

    database.add(instrument)
    database.commit()
    database.refresh(instrument)

    return instrument


# ------------------------------------------------------------
# Verify database timestamp column configuration.
# ------------------------------------------------------------

def test_timestamp_column_configuration():

    created = Asset.__table__.c.created_at
    updated = Asset.__table__.c.updated_at

    assert isinstance(created.type, BigInteger)
    assert isinstance(updated.type, BigInteger)

    assert created.nullable is False
    assert updated.nullable is False


# ------------------------------------------------------------
# Verify automatic timestamp generation.
# ------------------------------------------------------------

def test_automatic_timestamp_generation(asset):

    assert type(asset.created_at) is int
    assert type(asset.updated_at) is int

    assert asset.created_at > 0
    assert asset.updated_at > 0

    assert asset.updated_at <= utc_now_microseconds()


# ------------------------------------------------------------
# Verify actual SQLite storage types.
# ------------------------------------------------------------

def test_sqlite_timestamp_storage(database, asset):

    result = database.execute(
        text(
            "SELECT "
            "typeof(created_at) AS created_type, "
            "typeof(updated_at) AS updated_type "
            "FROM assets WHERE id = :asset_id"
        ),
        {"asset_id": asset.id},
    ).one()

    assert result.created_type == "integer"
    assert result.updated_type == "integer"


# ------------------------------------------------------------
# Verify exact UTC timestamp restoration.
# ------------------------------------------------------------

def test_utc_timestamp_restoration(asset):

    for stored in (
        asset.created_at,
        asset.updated_at,
    ):

        restored = epoch_microseconds_to_datetime(
            stored
        )

        assert restored.tzinfo is timezone.utc

        assert datetime_to_epoch_microseconds(
            restored
        ) == stored


# ------------------------------------------------------------
# Verify creation timestamp remains unchanged.
# ------------------------------------------------------------

def test_creation_timestamp_preserved(database, asset):

    original = asset.created_at

    asset.name = "Gold Spot / US Dollar"

    database.commit()
    database.refresh(asset)

    assert asset.created_at == original


# ------------------------------------------------------------
# Verify automatic modification timestamp.
#
# Use a deterministic timestamp instead of sleeping or
# depending on real system clock timing.
# ------------------------------------------------------------

def test_automatic_modification_timestamp(
    database, asset, monkeypatch
):
    """Verify automatic timestamp updates using a controlled UTC clock."""

    from app.core import time_utils

    original_created = asset.created_at
    original_updated = asset.updated_at

    # Simulate an update exactly one second later.
    expected_updated = original_updated + 1_000_000

    controlled_datetime = epoch_microseconds_to_datetime(
        expected_updated
    )

    # Replace the centralized clock rather than SQLAlchemy's
    # internally managed timestamp callback.
    monkeypatch.setattr(
        time_utils,
        "utc_now",
        lambda: controlled_datetime,
    )

    # Verify the production timestamp utility sees the new clock.
    assert utc_now_microseconds() == expected_updated

    asset.name = "Updated Gold Instrument"

    database.commit()
    database.refresh(asset)

    # Creation time must remain unchanged.
    assert asset.created_at == original_created

    # Modification time must reflect the controlled UTC clock.
    assert asset.updated_at == expected_updated
    assert asset.updated_at > original_updated



# ------------------------------------------------------------
# Verify persistence across database connections.
# ------------------------------------------------------------

def test_timestamp_persistence(database, asset):

    asset_id = asset.id

    expected_created = asset.created_at
    expected_updated = asset.updated_at

    engine = database.get_bind()

    database.close()

    with Session(engine) as new_session:

        restored = new_session.get(
            Asset,
            asset_id,
        )

        assert restored is not None

        assert restored.created_at == expected_created
        assert restored.updated_at == expected_updated


# ------------------------------------------------------------
# Verify database rejects NULL creation timestamps.
# ------------------------------------------------------------

def test_creation_timestamp_cannot_be_null(
    database, asset
):

    with pytest.raises(IntegrityError):

        database.execute(
            text(
                "UPDATE assets "
                "SET created_at = NULL "
                "WHERE id = :asset_id"
            ),
            {"asset_id": asset.id},
        )

    database.rollback()


# ------------------------------------------------------------
# Verify database rejects NULL modification timestamps.
# ------------------------------------------------------------

def test_modification_timestamp_cannot_be_null(
    database, asset
):

    with pytest.raises(IntegrityError):

        database.execute(
            text(
                "UPDATE assets "
                "SET updated_at = NULL "
                "WHERE id = :asset_id"
            ),
            {"asset_id": asset.id},
        )

    database.rollback()


# ------------------------------------------------------------
# Verify unchanged records retain their timestamps.
# ------------------------------------------------------------

def test_unchanged_asset_preserves_timestamps(
    database, asset
):

    original_created = asset.created_at
    original_updated = asset.updated_at

    database.commit()
    database.refresh(asset)

    assert asset.created_at == original_created
    assert asset.updated_at == original_updated
