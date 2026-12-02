# ============================================================
# TradePulse - Market Tick Model Tests
# ============================================================
# Purpose:
# Verify correct storage and retrieval of individual
# financial market updates.
#
# Financial accuracy:
# Validate exact price, volume and spread reconstruction.
#
# Timestamp accuracy:
# Verify UTC microsecond storage and reconstruction.
#
# Safety:
# All tests use isolated in-memory SQLite databases.
# The actual TradePulse database is not modified.
#
# Future integration:
# Market data ingestion, candle generation, indicators,
# trading strategies, predictions and risk management.
# ============================================================

from decimal import Decimal

import pytest

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database.base import Base
from app.database.session import create_database_engine

from app.models.asset_category import AssetCategory
from app.models.asset import Asset
from app.models.market_tick import MarketTick

from app.core.financial_precision import (
    decimal_to_scaled_int,
    scaled_int_to_decimal,
)

from app.core.time_utils import (
    parse_iso_timestamp,
    datetime_to_epoch_microseconds,
    epoch_microseconds_to_datetime,
    utc_now_microseconds,
)


# ------------------------------------------------------------
# Sample market event timestamps.
# ------------------------------------------------------------

EVENT_TIME = parse_iso_timestamp(
    "2026-12-02T14:30:00.123456Z"
)

RECEIVED_TIME = parse_iso_timestamp(
    "2026-12-02T14:30:00.223456Z"
)


# ------------------------------------------------------------
# Create an isolated database for each test.
# ------------------------------------------------------------

@pytest.fixture
def database():

    engine = create_database_engine(
        "sqlite:///:memory:"
    )

    Base.metadata.create_all(
        engine,
        tables=[
            AssetCategory.__table__,
            Asset.__table__,
            MarketTick.__table__,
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

    return instrument


# ------------------------------------------------------------
# Build a sample market tick.
#
# Overrides allow individual tests to simulate different
# provider capabilities and market update formats.
# ------------------------------------------------------------

def create_tick(asset_id, **overrides):

    values = {
        "asset_id": asset_id,
        "provider": "SAMPLE_PROVIDER",
        "provider_symbol": "XAUUSD",
        "provider_tick_id": "TICK-10001",

        "bid_price": decimal_to_scaled_int(
            "4250.120", 3
        ),

        "ask_price": decimal_to_scaled_int(
            "4250.150", 3
        ),

        "last_price": decimal_to_scaled_int(
            "4250.135", 3
        ),

        "volume": decimal_to_scaled_int(
            "12.5000", 4
        ),

        "price_precision": 3,
        "quantity_precision": 4,

        "event_timestamp":
            datetime_to_epoch_microseconds(
                EVENT_TIME
            ),

        "received_timestamp":
            datetime_to_epoch_microseconds(
                RECEIVED_TIME
            ),
    }

    values.update(overrides)

    return MarketTick(**values)


# ------------------------------------------------------------
# Create and persist a sample market tick.
# ------------------------------------------------------------

@pytest.fixture
def tick(database, asset):

    record = create_tick(asset.id)

    database.add(record)
    database.commit()
    database.refresh(record)

    return record


# ------------------------------------------------------------
# 1. Verify market tick creation.
# ------------------------------------------------------------

def test_market_tick_creation(tick):

    assert tick.id is not None

    assert tick.provider == "SAMPLE_PROVIDER"

    assert tick.provider_symbol == "XAUUSD"

    assert tick.provider_tick_id == "TICK-10001"


# ------------------------------------------------------------
# 2. Verify financial instrument relationship.
# ------------------------------------------------------------

def test_asset_relationship(tick):

    assert tick.asset.symbol == "XAUUSD"

    assert tick.asset.exchange == "OTC"


# ------------------------------------------------------------
# 3. Verify asset category relationship.
# ------------------------------------------------------------

def test_asset_category_relationship(tick):

    assert tick.asset.category.code == "METAL"


# ------------------------------------------------------------
# 4. Verify exact bid price reconstruction.
# ------------------------------------------------------------

def test_exact_bid_price(tick):

    result = scaled_int_to_decimal(
        tick.bid_price,
        tick.price_precision,
    )

    assert result == Decimal("4250.120")


# ------------------------------------------------------------
# 5. Verify exact ask price reconstruction.
# ------------------------------------------------------------

def test_exact_ask_price(tick):

    result = scaled_int_to_decimal(
        tick.ask_price,
        tick.price_precision,
    )

    assert result == Decimal("4250.150")


# ------------------------------------------------------------
# 6. Verify exact last price reconstruction.
# ------------------------------------------------------------

def test_exact_last_price(tick):

    result = scaled_int_to_decimal(
        tick.last_price,
        tick.price_precision,
    )

    assert result == Decimal("4250.135")


# ------------------------------------------------------------
# 7. Verify exact reported volume reconstruction.
# ------------------------------------------------------------

def test_exact_volume(tick):

    result = scaled_int_to_decimal(
        tick.volume,
        tick.quantity_precision,
    )

    assert result == Decimal("12.5000")


# ------------------------------------------------------------
# 8. Verify exact bid-ask spread.
# ------------------------------------------------------------

def test_exact_spread(tick):

    bid = scaled_int_to_decimal(
        tick.bid_price,
        tick.price_precision,
    )

    ask = scaled_int_to_decimal(
        tick.ask_price,
        tick.price_precision,
    )

    assert ask - bid == Decimal("0.030")


# ------------------------------------------------------------
# 9. Verify market event timestamp.
# ------------------------------------------------------------

def test_event_timestamp(tick):

    restored = epoch_microseconds_to_datetime(
        tick.event_timestamp
    )

    assert restored == EVENT_TIME


# ------------------------------------------------------------
# 10. Verify market data receipt timestamp.
# ------------------------------------------------------------

def test_received_timestamp(tick):

    restored = epoch_microseconds_to_datetime(
        tick.received_timestamp
    )

    assert restored == RECEIVED_TIME


# ------------------------------------------------------------
# 11. Verify event-to-receipt time difference.
# ------------------------------------------------------------

def test_event_receipt_difference(tick):

    difference = (
        tick.received_timestamp
        - tick.event_timestamp
    )

    assert difference == 100000


# ------------------------------------------------------------
# 12. Verify automatic creation timestamp.
# ------------------------------------------------------------

def test_automatic_creation_timestamp(tick):

    assert type(tick.created_at) is int

    assert tick.created_at > 0

    assert tick.created_at <= utc_now_microseconds()


# ------------------------------------------------------------
# 13. Support bid-only market updates.
# ------------------------------------------------------------

def test_bid_only_tick(database, asset):

    record = create_tick(
        asset.id,
        ask_price=None,
        last_price=None,
    )

    database.add(record)
    database.commit()
    database.refresh(record)

    assert record.bid_price is not None
    assert record.ask_price is None
    assert record.last_price is None


# ------------------------------------------------------------
# 14. Support ask-only market updates.
# ------------------------------------------------------------

def test_ask_only_tick(database, asset):

    record = create_tick(
        asset.id,
        bid_price=None,
        last_price=None,
    )

    database.add(record)
    database.commit()
    database.refresh(record)

    assert record.ask_price is not None
    assert record.bid_price is None
    assert record.last_price is None


# ------------------------------------------------------------
# 15. Support last-price-only market updates.
# ------------------------------------------------------------

def test_last_price_only_tick(database, asset):

    record = create_tick(
        asset.id,
        bid_price=None,
        ask_price=None,
    )

    database.add(record)
    database.commit()
    database.refresh(record)

    assert record.last_price is not None
    assert record.bid_price is None
    assert record.ask_price is None


# ------------------------------------------------------------
# 16. Missing volume must remain missing.
# ------------------------------------------------------------

def test_missing_volume(database, asset):

    record = create_tick(
        asset.id,
        volume=None,
    )

    database.add(record)
    database.commit()
    database.refresh(record)

    assert record.volume is None


# ------------------------------------------------------------
# 17. Zero volume is different from missing volume.
# ------------------------------------------------------------

def test_zero_volume(database, asset):

    record = create_tick(
        asset.id,
        volume=0,
    )

    database.add(record)
    database.commit()
    database.refresh(record)

    assert record.volume == 0
    assert record.volume is not None


# ------------------------------------------------------------
# 18. Providers may not supply unique event identifiers.
# ------------------------------------------------------------

def test_missing_provider_tick_id(database, asset):

    record = create_tick(
        asset.id,
        provider_tick_id=None,
    )

    database.add(record)
    database.commit()
    database.refresh(record)

    assert record.provider_tick_id is None


# ------------------------------------------------------------
# 19. Historical tick precision must remain unchanged
# when the financial instrument configuration changes.
# ------------------------------------------------------------

def test_historical_precision_preserved(
    database,
    asset,
    tick,
):

    asset.price_precision = 5
    asset.quantity_precision = 6

    database.commit()
    database.refresh(tick)

    assert tick.asset.price_precision == 5
    assert tick.asset.quantity_precision == 6

    assert tick.price_precision == 3
    assert tick.quantity_precision == 4

    restored_price = scaled_int_to_decimal(
        tick.last_price,
        tick.price_precision,
    )

    restored_volume = scaled_int_to_decimal(
        tick.volume,
        tick.quantity_precision,
    )

    assert restored_price == Decimal("4250.135")

    assert restored_volume == Decimal("12.5000")


# ------------------------------------------------------------
# 20. Verify actual SQLite integer storage.
# ------------------------------------------------------------

def test_sqlite_integer_storage(database, tick):

    result = database.execute(
        text(
            """
            SELECT
                typeof(bid_price),
                typeof(ask_price),
                typeof(last_price),
                typeof(volume),
                typeof(event_timestamp),
                typeof(received_timestamp),
                typeof(created_at)
            FROM market_ticks
            WHERE id = :tick_id
            """
        ),
        {"tick_id": tick.id},
    ).one()

    assert tuple(result) == ("integer",) * 7


# ============================================================
# Invalid Market Tick and Database Integrity Tests
# ============================================================
# Purpose:
# Verify that malformed market updates cannot be persisted
# in the database when they violate storage constraints.
#
# Future integration:
# The market data validation engine will perform additional
# provider-specific and instrument-specific validation
# before market data can influence trading decisions.
# ============================================================

from sqlalchemy.exc import IntegrityError


# ------------------------------------------------------------
# Reject invalid market data provider identification.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "field,value,constraint",
    [
        (
            "provider",
            "",
            "valid_provider",
        ),
        (
            "provider",
            "   ",
            "valid_provider",
        ),
        (
            "provider",
            "A" * 101,
            "valid_provider",
        ),
        (
            "provider_symbol",
            "",
            "valid_provider_symbol",
        ),
        (
            "provider_symbol",
            "A" * 101,
            "valid_provider_symbol",
        ),
        (
            "provider_tick_id",
            "",
            "valid_provider_tick_id",
        ),
        (
            "provider_tick_id",
            "A" * 256,
            "valid_provider_tick_id",
        ),
    ],
)
def test_invalid_provider_identification(
    database,
    asset,
    field,
    value,
    constraint,
):

    record = create_tick(
        asset.id,
        **{field: value},
    )

    database.add(record)

    with pytest.raises(
        IntegrityError,
        match=f"ck_market_ticks_{constraint}",
    ):
        database.commit()

    database.rollback()


# ------------------------------------------------------------
# Reject market updates without any reported price.
# ------------------------------------------------------------

def test_missing_all_prices(database, asset):

    record = create_tick(
        asset.id,
        bid_price=None,
        ask_price=None,
        last_price=None,
    )

    database.add(record)

    with pytest.raises(
        IntegrityError,
        match="ck_market_ticks_price_information_required",
    ):
        database.commit()

    database.rollback()


# ------------------------------------------------------------
# Reject fractional scaled financial prices.
#
# Financial prices must already be converted into exact
# whole-number scaled integers before database insertion.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "field",
    [
        "bid_price",
        "ask_price",
        "last_price",
    ],
)
def test_fractional_scaled_price(
    database,
    asset,
    field,
):

    record = create_tick(
        asset.id,
        **{field: 4250135.5},
    )

    database.add(record)

    with pytest.raises(
        IntegrityError,
        match=f"ck_market_ticks_valid_{field}",
    ):
        database.commit()

    database.rollback()


# ------------------------------------------------------------
# Reject negative or fractional scaled volume.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "volume",
    [
        -1,
        125000.5,
    ],
)
def test_invalid_volume(
    database,
    asset,
    volume,
):

    record = create_tick(
        asset.id,
        volume=volume,
    )

    database.add(record)

    with pytest.raises(
        IntegrityError,
        match="ck_market_ticks_valid_volume",
    ):
        database.commit()

    database.rollback()


# ------------------------------------------------------------
# Reject invalid decimal precision configurations.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "field,value",
    [
        ("price_precision", -1),
        ("price_precision", 19),
        ("price_precision", 3.5),
        ("quantity_precision", -1),
        ("quantity_precision", 19),
        ("quantity_precision", 4.5),
    ],
)
def test_invalid_tick_precision(
    database,
    asset,
    field,
    value,
):

    record = create_tick(
        asset.id,
        **{field: value},
    )

    database.add(record)

    with pytest.raises(
        IntegrityError,
        match=f"ck_market_ticks_valid_{field}",
    ):
        database.commit()

    database.rollback()


# ------------------------------------------------------------
# Reject fractional UTC microsecond timestamps.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "field",
    [
        "event_timestamp",
        "received_timestamp",
        "created_at",
    ],
)
def test_fractional_timestamp(
    database,
    asset,
    field,
):

    record = create_tick(
        asset.id,
        **{field: 1796221800123456.5},
    )

    database.add(record)

    with pytest.raises(
        IntegrityError,
        match=f"ck_market_ticks_valid_{field}",
    ):
        database.commit()

    database.rollback()


# ------------------------------------------------------------
# Reject timestamps outside Python's supported datetime
# range, even when they fit within a database integer.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "field,value",
    [
        ("event_timestamp", -62135596800000001),
        ("event_timestamp", 253402300800000000),
        ("received_timestamp", -62135596800000001),
        ("received_timestamp", 253402300800000000),
        ("created_at", -62135596800000001),
        ("created_at", 253402300800000000),
    ],
)
def test_timestamp_outside_supported_range(
    database,
    asset,
    field,
    value,
):

    record = create_tick(
        asset.id,
        **{field: value},
    )

    database.add(record)

    with pytest.raises(
        IntegrityError,
        match=f"ck_market_ticks_valid_{field}",
    ):
        database.commit()

    database.rollback()


# ------------------------------------------------------------
# Reject market ticks referencing nonexistent instruments.
# ------------------------------------------------------------

def test_invalid_asset_reference(database, asset):

    record = create_tick(
        asset.id + 1000000,
    )

    database.add(record)

    with pytest.raises(
        IntegrityError,
        match="FOREIGN KEY constraint failed",
    ):
        database.commit()

    database.rollback()


# ------------------------------------------------------------
# Required database fields must not contain NULL.
#
# Direct SQL updates verify the database constraints
# independently of ORM defaults.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "field",
    [
        "asset_id",
        "provider",
        "provider_symbol",
        "price_precision",
        "quantity_precision",
        "event_timestamp",
        "received_timestamp",
    ],
)
def test_required_tick_field(
    database,
    tick,
    field,
):

    tick_id = tick.id

    # Field names come exclusively from fixed test parameters.

    with pytest.raises(
        IntegrityError,
        match=f"NOT NULL constraint failed: market_ticks.{field}",
    ):

        database.execute(
            text(
                f"UPDATE market_ticks "
                f"SET {field} = NULL "
                f"WHERE id = :tick_id"
            ),
            {"tick_id": tick_id},
        )

    database.rollback()

    database.refresh(tick)

    assert getattr(tick, field) is not None


# ------------------------------------------------------------
# Protect financial instruments referenced by historical
# market data from accidental deletion.
# ------------------------------------------------------------

def test_referenced_asset_deletion_rejected(
    database,
    asset,
    tick,
):

    asset_id = asset.id
    tick_id = tick.id

    database.delete(asset)

    with pytest.raises(
        IntegrityError,
        match="FOREIGN KEY constraint failed",
    ):
        database.commit()

    database.rollback()

    # Both the asset and its historical tick must survive.

    assert database.get(Asset, asset_id) is not None

    assert database.get(MarketTick, tick_id) is not None


# ============================================================
# Duplicate Detection and Integer Boundary Tests
# ============================================================
# Purpose:
# Protect historical market data against duplicate provider
# events, invalid integer storage and timestamp overflow.
#
# Future integration:
# Provider-specific event identity, ingestion deduplication,
# data quality monitoring and reliable candle generation.
# ============================================================

from app.core.financial_precision import (
    SQLITE_INTEGER_MIN,
    SQLITE_INTEGER_MAX,
)


# ------------------------------------------------------------
# Reject repeated provider event identifiers within the
# same provider, asset and provider symbol.
# ------------------------------------------------------------

def test_duplicate_provider_event(database, asset, tick):

    duplicate = create_tick(asset.id)

    database.add(duplicate)

    with pytest.raises(
        IntegrityError,
        match="UNIQUE constraint failed",
    ):
        database.commit()

    database.rollback()

    count = database.execute(
        text("SELECT COUNT(*) FROM market_ticks")
    ).scalar_one()

    assert count == 1


# ------------------------------------------------------------
# Different providers, provider symbols or event identifiers
# may legitimately report events at identical timestamps.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "field,value",
    [
        ("provider", "SECOND_PROVIDER"),
        ("provider_symbol", "GOLD_USD"),
        ("provider_tick_id", "TICK-10002"),
    ],
)
def test_distinct_provider_events(
    database,
    asset,
    tick,
    field,
    value,
):

    second_tick = create_tick(
        asset.id,
        **{field: value},
    )

    database.add(second_tick)
    database.commit()
    database.refresh(second_tick)

    assert second_tick.id != tick.id

    assert (
        second_tick.event_timestamp
        == tick.event_timestamp
    )

    count = database.execute(
        text("SELECT COUNT(*) FROM market_ticks")
    ).scalar_one()

    assert count == 2


# ------------------------------------------------------------
# Missing provider event identifiers must not cause
# legitimate market updates to be incorrectly discarded.
# ------------------------------------------------------------

def test_multiple_events_without_provider_id(
    database,
    asset,
):

    first = create_tick(
        asset.id,
        provider_tick_id=None,
    )

    second = create_tick(
        asset.id,
        provider_tick_id=None,
    )

    database.add_all([first, second])
    database.commit()

    assert first.id != second.id

    assert first.provider_tick_id is None
    assert second.provider_tick_id is None

    count = database.execute(
        text("SELECT COUNT(*) FROM market_ticks")
    ).scalar_one()

    assert count == 2


# ------------------------------------------------------------
# Verify exact storage at signed 64-bit integer boundaries.
#
# Negative prices are allowed at the generic storage layer.
# Instrument-specific validation will be implemented later.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "field,value",
    [
        ("bid_price", SQLITE_INTEGER_MIN),
        ("bid_price", SQLITE_INTEGER_MAX),
        ("ask_price", SQLITE_INTEGER_MIN),
        ("ask_price", SQLITE_INTEGER_MAX),
        ("last_price", SQLITE_INTEGER_MIN),
        ("last_price", SQLITE_INTEGER_MAX),
        ("volume", SQLITE_INTEGER_MAX),
    ],
)
def test_valid_financial_integer_boundary(
    database,
    asset,
    field,
    value,
):

    record = create_tick(
        asset.id,
        **{field: value},
    )

    database.add(record)
    database.commit()
    database.refresh(record)

    assert getattr(record, field) == value

    result = database.execute(
        text(
            f"SELECT typeof({field}) "
            "FROM market_ticks "
            "WHERE id = :tick_id"
        ),
        {"tick_id": record.id},
    ).scalar_one()

    assert result == "integer"


# ------------------------------------------------------------
# Verify database-level protection against positive integer
# overflow using direct SQL.
#
# SQL literals bypass Python's SQLite integer binding limit.
# This tests the database constraint itself.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "field",
    [
        "bid_price",
        "ask_price",
        "last_price",
        "volume",
    ],
)
def test_direct_sql_integer_overflow(
    database,
    tick,
    field,
):

    tick_id = tick.id

    original_value = getattr(tick, field)

    overflow_value = SQLITE_INTEGER_MAX + 1

    with pytest.raises(
        IntegrityError,
        match=f"ck_market_ticks_valid_{field}",
    ):

        database.execute(
            text(
                f"UPDATE market_ticks "
                f"SET {field} = {overflow_value} "
                "WHERE id = :tick_id"
            ),
            {"tick_id": tick_id},
        )

    database.rollback()
    database.refresh(tick)

    assert getattr(tick, field) == original_value


# ------------------------------------------------------------
# Verify the minimum and maximum supported UTC timestamps.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "field,value",
    [
        ("event_timestamp", -62135596800000000),
        ("event_timestamp", 253402300799999999),
        ("received_timestamp", -62135596800000000),
        ("received_timestamp", 253402300799999999),
        ("created_at", -62135596800000000),
        ("created_at", 253402300799999999),
    ],
)
def test_valid_timestamp_boundary(
    database,
    asset,
    field,
    value,
):

    record = create_tick(
        asset.id,
        **{field: value},
    )

    database.add(record)
    database.commit()
    database.refresh(record)

    stored_value = getattr(record, field)

    assert stored_value == value

    restored_timestamp = epoch_microseconds_to_datetime(
        stored_value
    )

    assert (
        datetime_to_epoch_microseconds(
            restored_timestamp
        )
        == value
    )


# ------------------------------------------------------------
# Protect the record creation timestamp from NULL updates.
# ------------------------------------------------------------

def test_creation_timestamp_required(database, tick):

    tick_id = tick.id

    original_timestamp = tick.created_at

    with pytest.raises(
        IntegrityError,
        match=(
            "NOT NULL constraint failed: "
            "market_ticks.created_at"
        ),
    ):

        database.execute(
            text(
                """
                UPDATE market_ticks
                SET created_at = NULL
                WHERE id = :tick_id
                """
            ),
            {"tick_id": tick_id},
        )

    database.rollback()
    database.refresh(tick)

    assert tick.created_at == original_timestamp


# ------------------------------------------------------------
# Preserve provider clock discrepancies for later analysis.
#
# A provider timestamp may appear ahead of the local receipt
# timestamp because of clock synchronization differences.
#
# Storage acceptance does not mean trading eligibility.
# ------------------------------------------------------------

def test_provider_clock_discrepancy(database, asset):

    event_timestamp = datetime_to_epoch_microseconds(
        EVENT_TIME
    )

    received_timestamp = event_timestamp - 100000

    record = create_tick(
        asset.id,
        event_timestamp=event_timestamp,
        received_timestamp=received_timestamp,
    )

    database.add(record)
    database.commit()
    database.refresh(record)

    assert (
        record.received_timestamp
        - record.event_timestamp
        == -100000
    )
