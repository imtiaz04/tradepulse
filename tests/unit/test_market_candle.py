# ============================================================
# TradePulse - Market Candle Model Automated Tests
# ============================================================
#
# Purpose:
# Verify valid market candle storage, exact financial values,
# UTC timestamps, volume handling and candle lifecycle.
#
# Future integration:
# These tests protect the historical market data foundation
# used by technical indicators, strategy engines, AI/ML,
# backtesting and paper trading.
#
# All tests use isolated temporary in-memory databases.
# No live market data or project database is modified.
# ============================================================

from decimal import Decimal

import pytest

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.database.base import Base
from app.database.session import create_database_engine

from app.models.asset_category import AssetCategory
from app.models.asset import Asset
from app.models.market_candle import MarketCandle

from app.core.financial_precision import (
    decimal_to_scaled_int,
    scaled_int_to_decimal,
)

from app.core.time_utils import (
    parse_iso_timestamp,
    datetime_to_epoch_microseconds,
    epoch_microseconds_to_datetime,
)


# ------------------------------------------------------------
# Shared test timestamps.
# ------------------------------------------------------------

OPEN_TIME = datetime_to_epoch_microseconds(
    parse_iso_timestamp("2026-12-02T14:30:00Z")
)

END_TIME = datetime_to_epoch_microseconds(
    parse_iso_timestamp("2026-12-02T14:31:00Z")
)

RECEIVED_TIME = datetime_to_epoch_microseconds(
    parse_iso_timestamp("2026-12-02T14:31:00.100000Z")
)


# ------------------------------------------------------------
# Helper functions.
# ------------------------------------------------------------

def price(value):
    """Convert exact financial prices to scaled integers."""

    return decimal_to_scaled_int(value, 3)


def create_candle(asset_id, **overrides):
    """Create a standard candle with optional test overrides."""

    values = {
        "asset_id": asset_id,
        "provider": "SAMPLE_PROVIDER",
        "provider_symbol": "XAUUSD",
        "timeframe_seconds": 60,
        "price_basis": "MID",

        "open_price": price("4250.100"),
        "high_price": price("4253.200"),
        "low_price": price("4248.500"),
        "close_price": price("4252.800"),

        "volume": None,
        "volume_type": "UNKNOWN",
        "tick_count": 6,

        "price_precision": 3,
        "quantity_precision": 4,

        "open_timestamp": OPEN_TIME,
        "end_timestamp": END_TIME,
        "received_timestamp": RECEIVED_TIME,

        "is_closed": True,
    }

    values.update(overrides)

    return MarketCandle(**values)


# ------------------------------------------------------------
# Isolated database fixtures.
# ------------------------------------------------------------

@pytest.fixture
def database():
    """Provide a fresh temporary database for each test."""

    engine = create_database_engine("sqlite:///:memory:")

    try:

        Base.metadata.create_all(
            engine,
            tables=[
                Base.metadata.tables["asset_categories"],
                Base.metadata.tables["assets"],
                Base.metadata.tables["market_candles"],
            ],
        )

        with Session(engine) as session:

            yield session

    finally:

        engine.dispose()


@pytest.fixture
def asset(database):
    """Register a sample gold instrument."""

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


@pytest.fixture
def candle(database, asset):
    """Store and retrieve a standard completed candle."""

    record = create_candle(asset.id)

    database.add(record)
    database.commit()
    database.refresh(record)

    return record


# ------------------------------------------------------------
# 1. Candle creation and asset relationships.
# ------------------------------------------------------------

def test_candle_creation(candle):

    assert candle.id is not None
    assert candle.provider == "SAMPLE_PROVIDER"
    assert candle.provider_symbol == "XAUUSD"
    assert candle.timeframe_seconds == 60
    assert candle.price_basis == "MID"


def test_candle_asset_relationship(candle):

    assert candle.asset.symbol == "XAUUSD"
    assert candle.asset.category.code == "METAL"


# ------------------------------------------------------------
# 2. Exact OHLC financial values.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "field,expected",
    [
        ("open_price", "4250.100"),
        ("high_price", "4253.200"),
        ("low_price", "4248.500"),
        ("close_price", "4252.800"),
    ],
)
def test_exact_ohlc_prices(candle, field, expected):

    restored = scaled_int_to_decimal(
        getattr(candle, field),
        candle.price_precision,
    )

    assert restored == Decimal(expected)


# ------------------------------------------------------------
# 3. Candle body and price range.
# ------------------------------------------------------------

def test_candle_body(candle):

    body = scaled_int_to_decimal(
        candle.close_price - candle.open_price,
        candle.price_precision,
    )

    assert body == Decimal("2.700")


def test_candle_range(candle):

    price_range = scaled_int_to_decimal(
        candle.high_price - candle.low_price,
        candle.price_precision,
    )

    assert price_range == Decimal("4.700")


# ------------------------------------------------------------
# 4. UTC timestamps and candle duration.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "field,expected",
    [
        (
            "open_timestamp",
            "2026-12-02T14:30:00Z",
        ),
        (
            "end_timestamp",
            "2026-12-02T14:31:00Z",
        ),
        (
            "received_timestamp",
            "2026-12-02T14:31:00.100000Z",
        ),
    ],
)
def test_exact_utc_timestamps(candle, field, expected):

    restored = epoch_microseconds_to_datetime(
        getattr(candle, field)
    )

    assert restored == parse_iso_timestamp(expected)


def test_candle_duration(candle):

    duration = (
        candle.end_timestamp
        - candle.open_timestamp
    )

    assert duration == 60_000_000


# ------------------------------------------------------------
# 5. Volume handling.
# ------------------------------------------------------------

def test_missing_volume(candle):

    assert candle.volume is None
    assert candle.volume_type == "UNKNOWN"


def test_zero_volume(database, asset):

    record = create_candle(
        asset.id,
        volume=0,
        volume_type="TRADE",
    )

    database.add(record)
    database.commit()
    database.refresh(record)

    assert record.volume == 0
    assert record.volume_type == "TRADE"


def test_exact_trade_volume(database, asset):

    record = create_candle(
        asset.id,
        volume=decimal_to_scaled_int("125.7500", 4),
        volume_type="TRADE",
    )

    database.add(record)
    database.commit()
    database.refresh(record)

    # Volume must be present before exact decimal conversion.
    assert record.volume is not None

    restored = scaled_int_to_decimal(
        record.volume,
        record.quantity_precision,
    )

    assert restored == Decimal("125.7500")
    assert record.volume_type == "TRADE"


def test_tick_volume(database, asset):

    record = create_candle(
        asset.id,
        volume=decimal_to_scaled_int("125", 4),
        volume_type="TICK",
    )

    database.add(record)
    database.commit()
    database.refresh(record)

    # Volume must be present before exact decimal conversion.
    assert record.volume is not None

    restored = scaled_int_to_decimal(
        record.volume,
        record.quantity_precision,
    )

    assert restored == Decimal("125")
    assert record.volume_type == "TICK"


def test_tick_count(candle):

    assert candle.tick_count == 6


# ------------------------------------------------------------
# 6. Candle lifecycle and record timestamps.
# ------------------------------------------------------------

def test_completed_candle(candle):

    assert candle.is_closed is True


def test_default_developing_candle(database, asset):

    record = create_candle(asset.id)

    # Remove the explicit value to test the model default.

    del record.is_closed

    database.add(record)
    database.commit()
    database.refresh(record)

    assert record.is_closed is False


def test_developing_candle_update(database, asset):

    record = create_candle(
        asset.id,
        is_closed=False,
        received_timestamp=OPEN_TIME + 20_000_000,
    )

    database.add(record)
    database.commit()

    record.high_price = price("4255.000")
    record.low_price = price("4247.900")
    record.close_price = price("4254.500")
    record.tick_count = 12

    record.received_timestamp = (
        OPEN_TIME + 50_000_000
    )

    database.commit()
    database.refresh(record)

    assert record.high_price == 4255000
    assert record.low_price == 4247900
    assert record.close_price == 4254500
    assert record.tick_count == 12
    assert record.is_closed is False


def test_candle_completion(database, asset):

    record = create_candle(
        asset.id,
        is_closed=False,
        received_timestamp=OPEN_TIME + 20_000_000,
    )

    database.add(record)
    database.commit()

    record.is_closed = True
    record.received_timestamp = RECEIVED_TIME

    database.commit()
    database.refresh(record)

    assert record.is_closed is True
    assert record.received_timestamp == RECEIVED_TIME


def test_record_lifecycle_timestamps(
    database,
    asset,
    monkeypatch,
):

    from app.core import time_utils

    initial_time = parse_iso_timestamp(
        "2026-12-02T15:00:00Z"
    )

    updated_time = parse_iso_timestamp(
        "2026-12-02T15:00:01Z"
    )

    monkeypatch.setattr(
        time_utils,
        "utc_now",
        lambda: initial_time,
    )

    record = create_candle(asset.id)

    database.add(record)
    database.commit()
    database.refresh(record)

    initial_timestamp = (
        datetime_to_epoch_microseconds(initial_time)
    )

    assert record.created_at == initial_timestamp
    assert record.updated_at == initial_timestamp

    monkeypatch.setattr(
        time_utils,
        "utc_now",
        lambda: updated_time,
    )

    record.close_price = price("4252.900")

    database.commit()
    database.refresh(record)

    assert record.created_at == initial_timestamp

    assert record.updated_at == (
        datetime_to_epoch_microseconds(updated_time)
    )


# ------------------------------------------------------------
# 7. Supported price bases.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "price_basis",
    [
        "BID",
        "ASK",
        "MID",
        "LAST",
    ],
)
def test_supported_price_bases(
    database,
    asset,
    price_basis,
):

    record = create_candle(
        asset.id,
        price_basis=price_basis,
    )

    database.add(record)
    database.commit()
    database.refresh(record)

    assert record.price_basis == price_basis


# ------------------------------------------------------------
# 8. Configurable fixed-duration timeframes.
#
# Session-based daily, weekly and monthly candles require
# additional exchange calendar handling in later stages.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "timeframe_seconds",
    [
        1,
        5,
        10,
        15,
        20,
        30,
        60,
        180,
        300,
        900,
        1800,
        3600,
        7200,
        14400,
    ],
)
def test_supported_timeframes(
    database,
    asset,
    timeframe_seconds,
):

    end_timestamp = (
        OPEN_TIME
        + timeframe_seconds * 1_000_000
    )

    record = create_candle(
        asset.id,
        timeframe_seconds=timeframe_seconds,
        end_timestamp=end_timestamp,
        received_timestamp=end_timestamp + 100_000,
    )

    database.add(record)
    database.commit()
    database.refresh(record)

    assert record.timeframe_seconds == timeframe_seconds

    assert (
        record.end_timestamp - record.open_timestamp
        == timeframe_seconds * 1_000_000
    )


# ------------------------------------------------------------
# 9. Historical financial precision preservation.
# ------------------------------------------------------------

def test_historical_precision_preserved(
    database,
    asset,
    candle,
):

    asset.price_precision = 5
    asset.quantity_precision = 6

    database.commit()
    database.refresh(candle)

    assert candle.price_precision == 3
    assert candle.quantity_precision == 4

    restored = scaled_int_to_decimal(
        candle.close_price,
        candle.price_precision,
    )

    assert restored == Decimal("4252.800")


# ------------------------------------------------------------
# 10. Verify actual SQLite integer storage.
# ------------------------------------------------------------

def test_sqlite_integer_storage(database, asset):

    record = create_candle(
        asset.id,
        volume=decimal_to_scaled_int("125.7500", 4),
        volume_type="TRADE",
    )

    database.add(record)
    database.commit()
    database.refresh(record)

    fields = (
        "open_price",
        "high_price",
        "low_price",
        "close_price",
        "volume",
        "tick_count",
        "price_precision",
        "quantity_precision",
        "timeframe_seconds",
        "open_timestamp",
        "end_timestamp",
        "received_timestamp",
        "is_closed",
        "created_at",
        "updated_at",
    )

    for field in fields:

        storage_type = database.execute(
            text(
                f"SELECT typeof({field}) "
                "FROM market_candles "
                "WHERE id = :record_id"
            ),
            {"record_id": record.id},
        ).scalar_one()

        assert storage_type == "integer"


# ------------------------------------------------------------
# 11. Historical candle filtering.
#
# Verify that incomplete candles and incompatible price
# series are excluded from completed candle queries.
# ------------------------------------------------------------

def test_completed_historical_candle_filter(
    database,
    asset,
):

    first = create_candle(asset.id)

    second = create_candle(
        asset.id,
        open_timestamp=OPEN_TIME + 60_000_000,
        end_timestamp=END_TIME + 60_000_000,
        received_timestamp=RECEIVED_TIME + 60_000_000,
    )

    incomplete = create_candle(
        asset.id,
        open_timestamp=OPEN_TIME + 120_000_000,
        end_timestamp=END_TIME + 120_000_000,
        received_timestamp=OPEN_TIME + 130_000_000,
        is_closed=False,
    )

    different_basis = create_candle(
        asset.id,
        price_basis="BID",
    )

    different_provider = create_candle(
        asset.id,
        provider="SECOND_PROVIDER",
    )

    different_symbol = create_candle(
        asset.id,
        provider_symbol="GOLD_USD",
    )

    different_timeframe = create_candle(
        asset.id,
        timeframe_seconds=5,
        end_timestamp=OPEN_TIME + 5_000_000,
        received_timestamp=OPEN_TIME + 5_100_000,
    )

    database.add_all(
        [
            second,
            incomplete,
            different_basis,
            different_provider,
            different_symbol,
            different_timeframe,
            first,
        ]
    )

    database.commit()

    records = database.scalars(
        select(MarketCandle)
        .where(
            MarketCandle.asset_id == asset.id,
            MarketCandle.provider == "SAMPLE_PROVIDER",
            MarketCandle.provider_symbol == "XAUUSD",
            MarketCandle.timeframe_seconds == 60,
            MarketCandle.price_basis == "MID",
            MarketCandle.is_closed.is_(True),
        )
        .order_by(
            MarketCandle.open_timestamp.asc()
        )
    ).all()

    assert len(records) == 2

    assert [record.id for record in records] == [
        first.id,
        second.id,
    ]

    assert all(
        record.is_closed is True
        for record in records
    )


# ============================================================
# INVALID MARKET CANDLE AND DATABASE CONSTRAINT TESTS
# ============================================================
#
# Purpose:
# Ensure malformed market data cannot bypass database
# integrity protections and contaminate trading analysis.
#
# Future integration:
# The market data quality engine will reject invalid provider
# messages before database insertion. Database constraints
# provide an additional defensive protection layer.
# ============================================================

from sqlalchemy.exc import IntegrityError


# ------------------------------------------------------------
# Shared helper for rejected candle records.
# ------------------------------------------------------------

def assert_candle_rejected(
    database,
    asset,
    constraint_name,
    **overrides,
):
    """Verify that an invalid candle is rejected."""

    record = create_candle(
        asset.id,
        **overrides,
    )

    database.add(record)

    with pytest.raises(
        IntegrityError,
        match=constraint_name,
    ):
        database.commit()

    database.rollback()


# ------------------------------------------------------------
# 12. Invalid provider information.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "field,value,constraint",
    [
        ("provider", "", "valid_provider"),
        ("provider", "   ", "valid_provider"),
        ("provider", "X" * 101, "valid_provider"),

        ("provider_symbol", "", "valid_provider_symbol"),
        ("provider_symbol", "   ", "valid_provider_symbol"),
        ("provider_symbol", "X" * 101, "valid_provider_symbol"),
    ],
)
def test_invalid_candle_provider(
    database,
    asset,
    field,
    value,
    constraint,
):

    assert_candle_rejected(
        database,
        asset,
        constraint,
        **{field: value},
    )


# ------------------------------------------------------------
# 13. Invalid candle timeframes.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "timeframe",
    [
        0,
        -60,
        60.5,
    ],
)
def test_invalid_candle_timeframe(
    database,
    asset,
    timeframe,
):

    assert_candle_rejected(
        database,
        asset,
        "valid_timeframe",
        timeframe_seconds=timeframe,
    )


# ------------------------------------------------------------
# 14. Invalid price bases.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "price_basis",
    [
        "",
        "RANDOM",
        "mid",
    ],
)
def test_invalid_price_basis(
    database,
    asset,
    price_basis,
):

    assert_candle_rejected(
        database,
        asset,
        "valid_price_basis",
        price_basis=price_basis,
    )


# ------------------------------------------------------------
# 15. Fractional scaled financial values.
#
# Prices must be stored as exact scaled integers.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "field,value",
    [
        ("open_price", 4250100.5),
        ("high_price", 4253200.5),
        ("low_price", 4248500.5),
        ("close_price", 4252800.5),
    ],
)
def test_fractional_candle_price(
    database,
    asset,
    field,
    value,
):

    assert_candle_rejected(
        database,
        asset,
        f"valid_{field}",
        **{field: value},
    )


# ------------------------------------------------------------
# 16. Invalid OHLC mathematical relationships.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "overrides,constraint",
    [
        (
            {
                "open_price": 4254000,
            },
            "high_above_open",
        ),
        (
            {
                "close_price": 4254000,
            },
            "high_above_close",
        ),
        (
            {
                "open_price": 4247000,
            },
            "low_below_open",
        ),
        (
            {
                "close_price": 4247000,
            },
            "low_below_close",
        ),
        (
            {
                "high_price": 4247000,
                "low_price": 4254000,
            },
            "ck_market_candles_",
        ),
    ],
)
def test_invalid_ohlc_relationships(
    database,
    asset,
    overrides,
    constraint,
):

    assert_candle_rejected(
        database,
        asset,
        constraint,
        **overrides,
    )


# ------------------------------------------------------------
# 17. Invalid volume values.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "volume",
    [
        -1,
        1257500.5,
    ],
)
def test_invalid_candle_volume(
    database,
    asset,
    volume,
):

    assert_candle_rejected(
        database,
        asset,
        "valid_volume",
        volume=volume,
        volume_type="TRADE",
    )


# ------------------------------------------------------------
# 18. Invalid volume classifications.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "volume_type",
    [
        "",
        "INVALID",
        "trade",
    ],
)
def test_invalid_volume_type(
    database,
    asset,
    volume_type,
):

    assert_candle_rejected(
        database,
        asset,
        "valid_volume_type",
        volume=10000,
        volume_type=volume_type,
    )


# ------------------------------------------------------------
# 19. Missing volume consistency.
#
# A missing volume cannot be classified as a known
# trade volume or tick volume.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "volume_type",
    [
        "TRADE",
        "TICK",
    ],
)
def test_missing_volume_consistency(
    database,
    asset,
    volume_type,
):

    assert_candle_rejected(
        database,
        asset,
        "missing_volume_type",
        volume=None,
        volume_type=volume_type,
    )


# ------------------------------------------------------------
# 20. Invalid tick counts.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "tick_count",
    [
        -1,
        6.5,
    ],
)
def test_invalid_tick_count(
    database,
    asset,
    tick_count,
):

    assert_candle_rejected(
        database,
        asset,
        "valid_tick_count",
        tick_count=tick_count,
    )


# ------------------------------------------------------------
# 21. Invalid historical financial precision.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "field",
    [
        "price_precision",
        "quantity_precision",
    ],
)
@pytest.mark.parametrize(
    "value",
    [
        -1,
        19,
        3.5,
    ],
)
def test_invalid_candle_precision(
    database,
    asset,
    field,
    value,
):

    assert_candle_rejected(
        database,
        asset,
        f"valid_{field}",
        **{field: value},
    )


# ------------------------------------------------------------
# 22. Fractional UTC microsecond timestamps.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "field",
    [
        "open_timestamp",
        "end_timestamp",
        "received_timestamp",
        "created_at",
        "updated_at",
    ],
)
def test_fractional_candle_timestamp(
    database,
    asset,
    field,
):

    original_values = {
        "open_timestamp": OPEN_TIME,
        "end_timestamp": END_TIME,
        "received_timestamp": RECEIVED_TIME,
        "created_at": RECEIVED_TIME,
        "updated_at": RECEIVED_TIME,
    }

    invalid_value = original_values[field] + 0.5

    assert_candle_rejected(
        database,
        asset,
        f"valid_{field}",
        **{field: invalid_value},
    )


# ------------------------------------------------------------
# 23. UTC timestamp range protection.
#
# Supported datetime range:
# Year 0001 through year 9999.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "field",
    [
        "open_timestamp",
        "end_timestamp",
        "received_timestamp",
        "created_at",
        "updated_at",
    ],
)
@pytest.mark.parametrize(
    "value",
    [
        -62135596800000001,
        253402300800000000,
    ],
)
def test_out_of_range_candle_timestamp(
    database,
    asset,
    field,
    value,
):

    overrides = {field: value}

    # Keep the interval valid when testing timestamp limits.
    # This isolates timestamp range checks from interval
    # duration and ordering checks.

    if field == "open_timestamp":

        overrides["end_timestamp"] = (
            value + 60_000_000
        )

    elif field == "end_timestamp":

        overrides["open_timestamp"] = (
            value - 60_000_000
        )

    # At extreme boundaries both timestamps may be invalid.
    # Accept either timestamp range constraint in those cases.

    constraint = f"valid_{field}"

    if field in ("open_timestamp", "end_timestamp"):

        constraint = (
            "valid_open_timestamp|valid_end_timestamp"
        )

    assert_candle_rejected(
        database,
        asset,
        constraint,
        **overrides,
    )


# ------------------------------------------------------------
# 24. Invalid candle intervals.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "end_timestamp,constraint",
    [
        (
            OPEN_TIME,
            "valid_interval_order",
        ),
        (
            OPEN_TIME - 60_000_000,
            "valid_interval_order",
        ),
        (
            OPEN_TIME + 30_000_000,
            "valid_interval_duration",
        ),
        (
            END_TIME + 1,
            "valid_interval_duration",
        ),
    ],
)
def test_invalid_candle_interval(
    database,
    asset,
    end_timestamp,
    constraint,
):

    assert_candle_rejected(
        database,
        asset,
        constraint,
        end_timestamp=end_timestamp,
    )


# ------------------------------------------------------------
# 25. Invalid Boolean completion status.
#
# Use direct SQL to verify the database constraint rather
# than relying only on SQLAlchemy Boolean validation.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "invalid_status",
    [
        -1,
        2,
    ],
)
def test_invalid_closed_status(
    database,
    candle,
    invalid_status,
):

    with pytest.raises(
        IntegrityError,
        match="valid_closed_status",
    ):

        database.execute(
            text(
                "UPDATE market_candles "
                "SET is_closed = :status "
                "WHERE id = :candle_id"
            ),
            {
                "status": invalid_status,
                "candle_id": candle.id,
            },
        )

    database.rollback()

    assert candle.is_closed is True


# ------------------------------------------------------------
# 26. Nonexistent asset protection.
# ------------------------------------------------------------

def test_nonexistent_candle_asset(database, asset):

    record = create_candle(
        asset.id + 999999
    )

    database.add(record)

    with pytest.raises(
        IntegrityError,
        match="FOREIGN KEY",
    ):

        database.commit()

    database.rollback()


# ------------------------------------------------------------
# 27. Required candle fields.
#
# Direct SQL ensures database NOT NULL constraints are
# tested independently of ORM defaults.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "field",
    [
        "asset_id",
        "provider",
        "provider_symbol",
        "timeframe_seconds",
        "price_basis",
        "open_price",
        "high_price",
        "low_price",
        "close_price",
        "volume_type",
        "price_precision",
        "quantity_precision",
        "open_timestamp",
        "end_timestamp",
        "received_timestamp",
        "is_closed",
        "created_at",
    ],
)
def test_required_candle_field(
    database,
    candle,
    field,
):

    with pytest.raises(
        IntegrityError,
        match="NOT NULL",
    ):

        database.execute(
            text(
                f"UPDATE market_candles "
                f"SET {field} = NULL "
                "WHERE id = :candle_id"
            ),
            {
                "candle_id": candle.id,
            },
        )

    database.rollback()


# ------------------------------------------------------------
# 28. Referenced asset deletion protection.
#
# Historical market data must not disappear accidentally
# when an asset is removed from the active registry.
# ------------------------------------------------------------

def test_candle_asset_deletion_rejected(
    database,
    asset,
    candle,
):

    database.delete(asset)

    with pytest.raises(
        IntegrityError,
        match="FOREIGN KEY",
    ):

        database.commit()

    database.rollback()

    assert database.get(
        MarketCandle,
        candle.id,
    ) is not None


# ============================================================
# MARKET CANDLE DUPLICATE AND BOUNDARY TESTS
# ============================================================
#
# Purpose:
# Protect historical candle identity, financial integer
# boundaries, UTC timestamp limits and optional market data.
#
# Future integration:
# Reliable candle identity prevents duplicate observations
# from distorting technical indicators and trading strategies.
#
# Boundary testing provides additional protection against
# financial precision loss and database storage overflow.
# ============================================================

from app.core.financial_precision import (
    SQLITE_INTEGER_MIN,
    SQLITE_INTEGER_MAX,
)


MIN_TIMESTAMP = -62135596800000000
MAX_TIMESTAMP = 253402300799999999


# ------------------------------------------------------------
# 29. Duplicate candle protection.
# ------------------------------------------------------------

def test_duplicate_candle_rejected(
    database,
    asset,
    candle,
):

    duplicate = create_candle(asset.id)

    database.add(duplicate)

    with pytest.raises(
        IntegrityError,
        match="UNIQUE constraint failed",
    ):

        database.commit()

    database.rollback()

    records = database.scalars(
        select(MarketCandle)
    ).all()

    assert len(records) == 1
    assert records[0].id == candle.id


# ------------------------------------------------------------
# 30. Independent candle identities.
#
# Candles with different identity components must remain
# independent, even when other information is identical.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "identity_component",
    [
        "provider",
        "provider_symbol",
        "price_basis",
        "timeframe_seconds",
        "open_timestamp",
        "asset_id",
    ],
)
def test_independent_candle_identity(
    database,
    asset,
    candle,
    identity_component,
):

    overrides = {}

    if identity_component == "provider":

        overrides["provider"] = "SECOND_PROVIDER"

    elif identity_component == "provider_symbol":

        overrides["provider_symbol"] = "GOLD_USD"

    elif identity_component == "price_basis":

        overrides["price_basis"] = "ASK"

    elif identity_component == "timeframe_seconds":

        overrides["timeframe_seconds"] = 20

        overrides["end_timestamp"] = (
            OPEN_TIME + 20_000_000
        )

        overrides["received_timestamp"] = (
            OPEN_TIME + 20_100_000
        )

    elif identity_component == "open_timestamp":

        overrides["open_timestamp"] = (
            OPEN_TIME + 60_000_000
        )

        overrides["end_timestamp"] = (
            END_TIME + 60_000_000
        )

        overrides["received_timestamp"] = (
            RECEIVED_TIME + 60_000_000
        )

    elif identity_component == "asset_id":

        second_asset = Asset(
            category_id=asset.category_id,
            symbol="XAGUSD",
            name="Silver / US Dollar",
            exchange="OTC",
            base_currency="XAG",
            quote_currency="USD",
            price_precision=3,
            quantity_precision=4,
        )

        database.add(second_asset)
        database.flush()

        overrides["asset_id"] = second_asset.id

    # Select the asset separately to avoid passing asset_id
    # twice to the candle creation helper.

    selected_asset_id = overrides.pop(
        "asset_id",
        asset.id,
    )

    record = create_candle(
        selected_asset_id,
        **overrides,
    )

    database.add(record)
    database.commit()
    database.refresh(record)

    assert record.id != candle.id

    assert getattr(
        record,
        identity_component,
    ) != getattr(
        candle,
        identity_component,
    )

    records = database.scalars(
        select(MarketCandle)
    ).all()

    assert len(records) == 2


# ------------------------------------------------------------
# 31. Financial price storage boundaries.
#
# SQLite supports signed 64-bit integer storage.
# Negative prices remain possible for applicable markets.
#
# Preserve valid OHLC relationships while testing limits.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "field",
    [
        "open_price",
        "high_price",
        "low_price",
        "close_price",
    ],
)
@pytest.mark.parametrize(
    "boundary",
    [
        SQLITE_INTEGER_MIN,
        SQLITE_INTEGER_MAX,
    ],
)
def test_candle_price_integer_boundary(
    database,
    asset,
    field,
    boundary,
):

    overrides = {
        field: boundary,
    }

    if boundary == SQLITE_INTEGER_MIN:

        overrides["low_price"] = boundary

        if field == "high_price":

            overrides.update({
                "open_price": boundary,
                "close_price": boundary,
            })

    else:

        overrides["high_price"] = boundary

        if field == "low_price":

            overrides.update({
                "open_price": boundary,
                "close_price": boundary,
            })

    record = create_candle(
        asset.id,
        **overrides,
    )

    database.add(record)
    database.commit()
    database.refresh(record)

    assert getattr(record, field) == boundary

    restored = scaled_int_to_decimal(
        getattr(record, field),
        record.price_precision,
    )

    assert decimal_to_scaled_int(
        restored,
        record.price_precision,
    ) == boundary


# ------------------------------------------------------------
# 32. Maximum volume and tick count boundaries.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "field",
    [
        "volume",
        "tick_count",
    ],
)
def test_maximum_candle_activity(
    database,
    asset,
    field,
):

    # Boundary overrides may contain numeric values and labels.
    overrides: dict[str, int | str] = {
        field: SQLITE_INTEGER_MAX,
    }

    if field == "volume":

        overrides["volume_type"] = "TRADE"

    record = create_candle(
        asset.id,
        **overrides,
    )

    database.add(record)
    database.commit()
    database.refresh(record)

    assert getattr(
        record,
        field,
    ) == SQLITE_INTEGER_MAX


# ------------------------------------------------------------
# 33. Positive integer overflow protection.
#
# Direct SQL deliberately bypasses Python integer binding
# restrictions to test database-level protection.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "field",
    [
        "open_price",
        "high_price",
        "low_price",
        "close_price",
        "volume",
        "tick_count",
    ],
)
def test_candle_positive_integer_overflow(
    database,
    candle,
    field,
):

    candle_id = candle.id

    original_value = getattr(
        candle,
        field,
    )

    with pytest.raises(
        IntegrityError,
        match=f"valid_{field}",
    ):

        database.execute(
            text(
                f"UPDATE market_candles "
                f"SET {field} = 9223372036854775808 "
                "WHERE id = :candle_id"
            ),
            {
                "candle_id": candle_id,
            },
        )

    database.rollback()
    database.refresh(candle)

    assert getattr(
        candle,
        field,
    ) == original_value


# ------------------------------------------------------------
# 34. Supported UTC timestamp boundaries.
#
# Test minimum and maximum supported datetime values.
# Keep candle intervals mathematically valid.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "field",
    [
        "open_timestamp",
        "end_timestamp",
        "received_timestamp",
        "created_at",
        "updated_at",
    ],
)
@pytest.mark.parametrize(
    "boundary",
    [
        "minimum",
        "maximum",
    ],
)
def test_candle_timestamp_boundary(
    database,
    asset,
    field,
    boundary,
):

    duration = 60_000_000

    minimum = MIN_TIMESTAMP
    maximum = MAX_TIMESTAMP

    # An opening timestamp cannot equal the absolute
    # maximum timestamp because the candle must end later.
    #
    # An ending timestamp cannot equal the absolute
    # minimum timestamp because the candle must start earlier.

    if field == "open_timestamp":

        maximum -= duration

    elif field == "end_timestamp":

        minimum += duration

    value = (
        minimum
        if boundary == "minimum"
        else maximum
    )

    overrides = {
        field: value,
    }

    if field == "open_timestamp":

        overrides["end_timestamp"] = (
            value + duration
        )

    elif field == "end_timestamp":

        overrides["open_timestamp"] = (
            value - duration
        )

    record = create_candle(
        asset.id,
        **overrides,
    )

    database.add(record)
    database.commit()
    database.refresh(record)

    assert getattr(
        record,
        field,
    ) == value

    restored = epoch_microseconds_to_datetime(
        getattr(record, field)
    )

    assert datetime_to_epoch_microseconds(
        restored
    ) == value


# ------------------------------------------------------------
# 35. Remaining required-field protection.
# ------------------------------------------------------------

def test_candle_updated_at_required(
    database,
    candle,
):

    with pytest.raises(
        IntegrityError,
        match="NOT NULL",
    ):

        database.execute(
            text(
                "UPDATE market_candles "
                "SET updated_at = NULL "
                "WHERE id = :candle_id"
            ),
            {
                "candle_id": candle.id,
            },
        )

    database.rollback()
    database.refresh(candle)

    assert candle.updated_at is not None


# ------------------------------------------------------------
# 36. Flat-price candle.
#
# A candle may have identical open, high, low and close
# prices when no price movement occurs during its interval.
# ------------------------------------------------------------

def test_flat_price_candle(
    database,
    asset,
):

    flat_price = price("4250.000")

    record = create_candle(
        asset.id,
        open_price=flat_price,
        high_price=flat_price,
        low_price=flat_price,
        close_price=flat_price,
    )

    database.add(record)
    database.commit()
    database.refresh(record)

    assert (
        record.open_price
        == record.high_price
        == record.low_price
        == record.close_price
    )

    assert (
        record.high_price
        - record.low_price
    ) == 0


# ------------------------------------------------------------
# 37. Optional tick count.
#
# An unavailable tick count must remain unknown rather
# than being automatically represented as zero.
# ------------------------------------------------------------

def test_missing_candle_tick_count(
    database,
    asset,
):

    record = create_candle(
        asset.id,
        tick_count=None,
    )

    database.add(record)
    database.commit()
    database.refresh(record)

    assert record.tick_count is None


# ------------------------------------------------------------
# 38. Provider clock discrepancy.
#
# Preserve timestamp discrepancies for later investigation.
# Storage acceptance does not mean the candle is eligible
# for trading decisions.
#
# The market data quality engine will detect and block
# suspicious timestamp and candle completion conditions.
# ------------------------------------------------------------

def test_candle_provider_clock_discrepancy(
    database,
    asset,
):

    early_receipt = END_TIME - 100_000

    record = create_candle(
        asset.id,
        received_timestamp=early_receipt,
        is_closed=True,
    )

    database.add(record)
    database.commit()
    database.refresh(record)

    assert record.received_timestamp < record.end_timestamp

    assert (
        record.end_timestamp
        - record.received_timestamp
    ) == 100_000
