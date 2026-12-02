# ============================================================
# TradePulse - UTC Timestamp Unit Tests
# ============================================================
# Purpose:
# Verify accurate timestamp generation, timezone normalization,
# integer microsecond conversion and database storage.
#
# Safety:
# All database tests use isolated in-memory SQLite databases.
# No application database records are modified.
#
# Future integration:
# Market data freshness, trading signal expiration,
# experimental 20-second predictions, economic events,
# backtesting, latency monitoring and audit records.
# ============================================================

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from sqlalchemy import text

from app.database.session import create_database_engine

from app.core.time_utils import (
    UNIX_EPOCH,
    utc_now,
    ensure_utc,
    parse_iso_timestamp,
    datetime_to_epoch_microseconds,
    epoch_microseconds_to_datetime,
    utc_now_microseconds,
    format_utc_timestamp,
)


# ------------------------------------------------------------
# Current UTC timestamp generation.
# ------------------------------------------------------------

def test_current_utc_timestamp():
    """Verify timezone-aware UTC timestamp generation."""

    current = utc_now()

    assert isinstance(current, datetime)
    assert current.tzinfo is timezone.utc
    assert current.utcoffset() == timedelta(0)


def test_current_integer_timestamp():
    """Verify integer microsecond timestamp generation."""

    current = utc_now_microseconds()

    assert type(current) is int
    assert current > 0

    restored = epoch_microseconds_to_datetime(current)

    assert restored.tzinfo is timezone.utc


# ------------------------------------------------------------
# International timezone normalization.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "original",
    [
        "2026-12-02T09:30:00-05:00",
        "2026-12-02T20:00:00+05:30",
        "2026-12-02T23:30:00+09:00",
        "2026-12-02T14:30:00Z",
        "2026-12-02T14:30:00+00:00",
        "2026-12-02T06:30:00-08:00",
    ],
)
def test_international_timezone_conversion(original):
    """Normalize equivalent international times to UTC."""

    expected = datetime(
        2026, 12, 2, 14, 30,
        tzinfo=timezone.utc,
    )

    assert parse_iso_timestamp(original) == expected


@pytest.mark.parametrize(
    "month, expected_hour",
    [
        (1, 14),
        (7, 13),
    ],
)
def test_daylight_saving_conversion(
    month, expected_hour
):
    """Verify Eastern Time seasonal offset handling."""

    local_time = datetime(
        2026, month, 15, 9, 30,
        tzinfo=ZoneInfo("America/New_York"),
    )

    normalized = ensure_utc(local_time)

    assert normalized.hour == expected_hour
    assert normalized.minute == 30
    assert normalized.tzinfo is timezone.utc


def test_daylight_saving_repeated_hour():
    """Distinguish repeated local times during DST changes."""

    eastern = ZoneInfo("America/New_York")

    first = datetime(
        2026, 11, 1, 1, 30,
        tzinfo=eastern,
        fold=0,
    )

    second = datetime(
        2026, 11, 1, 1, 30,
        tzinfo=eastern,
        fold=1,
    )

    first_utc = ensure_utc(first)
    second_utc = ensure_utc(second)

    assert second_utc - first_utc == timedelta(hours=1)


# ------------------------------------------------------------
# Exact integer timestamp conversion.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "microseconds",
    [
        0,
        1,
        -1,
        999999,
        1000000,
        1796221800123456,
    ],
)
def test_epoch_microsecond_round_trip(microseconds):
    """Verify exact integer timestamp round-trip."""

    restored = epoch_microseconds_to_datetime(
        microseconds
    )

    assert datetime_to_epoch_microseconds(
        restored
    ) == microseconds

    assert restored.tzinfo is timezone.utc


def test_unix_epoch():
    """Verify the Unix epoch reference."""

    assert datetime_to_epoch_microseconds(
        UNIX_EPOCH
    ) == 0

    assert epoch_microseconds_to_datetime(
        0
    ) == UNIX_EPOCH


def test_microsecond_preservation():
    """Preserve all six supported fractional digits."""

    original = parse_iso_timestamp(
        "2026-12-02T14:30:00.123456Z"
    )

    stored = datetime_to_epoch_microseconds(
        original
    )

    restored = epoch_microseconds_to_datetime(
        stored
    )

    assert restored == original
    assert restored.microsecond == 123456


def test_timestamp_ordering():
    """Preserve chronological ordering in integer storage."""

    first = parse_iso_timestamp(
        "2026-12-02T14:30:00.123456Z"
    )

    second = first + timedelta(microseconds=1)

    first_integer = datetime_to_epoch_microseconds(
        first
    )

    second_integer = datetime_to_epoch_microseconds(
        second
    )

    assert second_integer > first_integer
    assert second_integer - first_integer == 1


# ------------------------------------------------------------
# Invalid timestamp protection.
# ------------------------------------------------------------

def test_timezone_naive_datetime_rejection():
    """Reject timestamps without timezone information."""

    with pytest.raises(ValueError):
        ensure_utc(
            datetime(2026, 12, 2, 14, 30)
        )


@pytest.mark.parametrize(
    "value",
    [
        "2026-12-02T14:30:00",
        "invalid",
        "",
        "2026-13-02T14:30:00Z",
        "2026-12-32T14:30:00Z",
    ],
)
def test_invalid_iso_timestamp(value):
    """Reject malformed or timezone-naive timestamps."""

    with pytest.raises(ValueError):
        parse_iso_timestamp(value)


@pytest.mark.parametrize(
    "value",
    [None, 123, 1.5, True],
)
def test_invalid_iso_input_type(value):
    """Reject nonstring ISO timestamp inputs."""

    with pytest.raises(TypeError):
        parse_iso_timestamp(value)


@pytest.mark.parametrize(
    "value",
    [None, "2026-12-02", 123, True],
)
def test_invalid_datetime_type(value):
    """Reject inputs that are not datetime objects."""

    with pytest.raises(TypeError):
        ensure_utc(value)


@pytest.mark.parametrize(
    "value",
    [1.5, True, False, "1000000", None],
)
def test_invalid_epoch_input_type(value):
    """Reject noninteger epoch timestamps."""

    with pytest.raises(TypeError):
        epoch_microseconds_to_datetime(value)


@pytest.mark.parametrize(
    "value",
    [10 ** 30, -(10 ** 30)],
)
def test_timestamp_overflow(value):
    """Reject timestamps outside the supported range."""

    with pytest.raises(ValueError):
        epoch_microseconds_to_datetime(value)


# ------------------------------------------------------------
# UTC timestamp formatting.
# ------------------------------------------------------------

def test_utc_timestamp_format():
    """Verify standardized UTC ISO timestamp formatting."""

    original = parse_iso_timestamp(
        "2026-12-02T09:30:00.123456-05:00"
    )

    assert format_utc_timestamp(original) == (
        "2026-12-02T14:30:00.123456Z"
    )


def test_formatted_timestamp_round_trip():
    """Verify formatted timestamps remain reversible."""

    original = parse_iso_timestamp(
        "2026-12-02T14:30:00.654321Z"
    )

    formatted = format_utc_timestamp(original)

    assert parse_iso_timestamp(formatted) == original


# ------------------------------------------------------------
# Trading-related timestamp calculations.
# ------------------------------------------------------------

def test_twenty_second_prediction_interval():
    """Verify exact calculation of a 20-second target."""

    generated = parse_iso_timestamp(
        "2026-12-02T14:30:00.123456Z"
    )

    target = generated + timedelta(seconds=20)

    generated_integer = datetime_to_epoch_microseconds(
        generated
    )

    target_integer = datetime_to_epoch_microseconds(
        target
    )

    assert target_integer - generated_integer == 20_000_000


def test_signal_expiry_interval():
    """Verify exact calculation of a 30-second expiry."""

    generated = parse_iso_timestamp(
        "2026-12-02T14:30:00Z"
    )

    expiry = generated + timedelta(seconds=30)

    assert (
        datetime_to_epoch_microseconds(expiry)
        - datetime_to_epoch_microseconds(generated)
    ) == 30_000_000


# ------------------------------------------------------------
# Actual SQLite timestamp storage verification.
# ------------------------------------------------------------

def test_sqlite_timestamp_storage_round_trip():
    """Verify exact timestamp storage and retrieval."""

    engine = create_database_engine(
        "sqlite:///:memory:"
    )

    try:
        original = parse_iso_timestamp(
            "2026-12-02T14:30:00.123456Z"
        )

        stored = datetime_to_epoch_microseconds(
            original
        )

        with engine.begin() as connection:

            connection.execute(
                text(
                    "CREATE TABLE timestamp_test ("
                    "id INTEGER PRIMARY KEY, "
                    "event_timestamp INTEGER NOT NULL)"
                )
            )

            connection.execute(
                text(
                    "INSERT INTO timestamp_test "
                    "(event_timestamp) VALUES (:timestamp)"
                ),
                {"timestamp": stored},
            )

            result = connection.execute(
                text(
                    "SELECT event_timestamp, "
                    "typeof(event_timestamp) AS storage_type "
                    "FROM timestamp_test"
                )
            ).one()

            assert result.storage_type == "integer"
            assert type(result.event_timestamp) is int

            restored = epoch_microseconds_to_datetime(
                result.event_timestamp
            )

            assert restored == original
            assert restored.microsecond == 123456
            assert restored.tzinfo is timezone.utc

    finally:
        engine.dispose()
