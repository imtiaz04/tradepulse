# ============================================================
# TradePulse - Timestamp Precision Protection Tests
# ============================================================
# Purpose:
# Prevent silent timestamp precision loss during parsing,
# UTC normalization and database storage.
#
# Safety:
# Database tests use isolated in-memory SQLite databases.
# No actual TradePulse database records are modified.
#
# Future integration:
# Market ticks, market candles, trading signals, early
# warnings, prediction evaluation and trade audit records.
# ============================================================

import pytest

from sqlalchemy import text

from app.core.time_utils import (
    parse_iso_timestamp,
    format_utc_timestamp,
    datetime_to_epoch_microseconds,
    epoch_microseconds_to_datetime,
)

from app.database.session import create_database_engine


# ------------------------------------------------------------
# Verify supported timestamp resolutions.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "timestamp,expected",
    [
        (
            "2026-12-02T14:30:00Z",
            "2026-12-02T14:30:00.000000Z",
        ),
        (
            "2026-12-02T14:30:00.1Z",
            "2026-12-02T14:30:00.100000Z",
        ),
        (
            "2026-12-02T14:30:00.123Z",
            "2026-12-02T14:30:00.123000Z",
        ),
        (
            "2026-12-02T14:30:00.123456Z",
            "2026-12-02T14:30:00.123456Z",
        ),
        (
            "2026-12-02T14:30:00.123456000Z",
            "2026-12-02T14:30:00.123456Z",
        ),
        (
            "2026-12-02T14:30:00.123456000000Z",
            "2026-12-02T14:30:00.123456Z",
        ),
        (
            "2026-12-02T14:30:00,123456000Z",
            "2026-12-02T14:30:00.123456Z",
        ),
        (
            "2026-12-02T14:30:00.000000000Z",
            "2026-12-02T14:30:00.000000Z",
        ),
    ],
)
def test_valid_timestamp_precision(timestamp, expected):

    parsed = parse_iso_timestamp(timestamp)

    assert format_utc_timestamp(parsed) == expected


# ------------------------------------------------------------
# Reject timestamps that would lose fractional precision.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "timestamp",
    [
        "2026-12-02T14:30:00.123456789Z",
        "2026-12-02T14:30:00.1234567Z",
        "2026-12-02T14:30:00.000000001Z",
        "2026-12-02T14:30:00.999999999Z",
        "2026-12-02T14:30:00.123456000001Z",
        "2026-12-02T14:30:00,123456789Z",
        "2026-12-02T14:30:00.1234567+05:30",
        "2026-12-02T14:30:00.1234567-05:00",
    ],
)
def test_lossy_timestamp_rejected(timestamp):

    with pytest.raises(
        ValueError,
        match="conversion would lose information",
    ):

        parse_iso_timestamp(timestamp)


# ------------------------------------------------------------
# Verify international timestamps normalize to UTC.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "timestamp",
    [
        "2026-12-02T14:30:00.123456000Z",
        "2026-12-02T20:00:00.123456000+05:30",
        "2026-12-02T09:30:00.123456000-05:00",
        "2026-12-02T23:30:00.123456000+09:00",
    ],
)
def test_international_timestamp_normalization(timestamp):

    parsed = parse_iso_timestamp(timestamp)

    assert format_utc_timestamp(parsed) == (
        "2026-12-02T14:30:00.123456Z"
    )


# ------------------------------------------------------------
# Reject fractional timezone offsets that lose precision.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "timestamp",
    [
        "2026-12-02T14:30:00+05:30:00.1234567",
        "2026-12-02T14:30:00-05:00:00.000000001",
        "2026-12-02T14:30:00+05:30:00,123456789",
    ],
)
def test_lossy_timezone_precision_rejected(timestamp):

    with pytest.raises(
        ValueError,
        match="conversion would lose information",
    ):

        parse_iso_timestamp(timestamp)


# ------------------------------------------------------------
# Verify additional trailing zeros preserve exact values.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "extended_timestamp",
    [
        "2026-12-02T14:30:00.123456000Z",
        "2026-12-02T14:30:00.123456000000Z",
    ],
)
def test_exact_trailing_zero_equivalence(extended_timestamp):

    original = parse_iso_timestamp(
        "2026-12-02T14:30:00.123456Z"
    )

    extended = parse_iso_timestamp(
        extended_timestamp
    )

    assert original == extended

    assert datetime_to_epoch_microseconds(
        original
    ) == datetime_to_epoch_microseconds(
        extended
    )


# ------------------------------------------------------------
# Verify ordering of distinct microsecond timestamps.
# ------------------------------------------------------------

def test_timestamp_ordering_preserved():

    timestamps = [
        "2026-12-02T14:30:00.123455Z",
        "2026-12-02T14:30:00.123456Z",
        "2026-12-02T14:30:00.123457Z",
    ]

    stored = [
        datetime_to_epoch_microseconds(
            parse_iso_timestamp(timestamp)
        )
        for timestamp in timestamps
    ]

    assert stored[0] < stored[1] < stored[2]

    assert stored[1] - stored[0] == 1
    assert stored[2] - stored[1] == 1


# ------------------------------------------------------------
# Verify exact timestamp storage and retrieval in SQLite.
# ------------------------------------------------------------

def test_timestamp_precision_database_roundtrip():

    engine = create_database_engine(
        "sqlite:///:memory:"
    )

    try:

        original = parse_iso_timestamp(
            "2026-12-02T14:30:00.123456000Z"
        )

        stored_value = datetime_to_epoch_microseconds(
            original
        )

        with engine.begin() as connection:

            connection.execute(
                text(
                    "CREATE TABLE timestamp_test ("
                    "event_timestamp BIGINT NOT NULL)"
                )
            )

            connection.execute(
                text(
                    "INSERT INTO timestamp_test "
                    "(event_timestamp) VALUES (:timestamp)"
                ),
                {"timestamp": stored_value},
            )

            result = connection.execute(
                text(
                    "SELECT event_timestamp, "
                    "typeof(event_timestamp) AS storage_type "
                    "FROM timestamp_test"
                )
            ).one()

            assert result.storage_type == "integer"

            assert result.event_timestamp == stored_value

            restored = epoch_microseconds_to_datetime(
                result.event_timestamp
            )

            assert restored == original

            assert format_utc_timestamp(restored) == (
                "2026-12-02T14:30:00.123456Z"
            )

    finally:

        engine.dispose()
