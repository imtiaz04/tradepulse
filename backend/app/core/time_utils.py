# ============================================================
# TradePulse - UTC Timestamp Utility
# ============================================================
# Purpose:
# Provide consistent, timezone-aware timestamp handling
# across international financial markets.
#
# Current implementation:
# - Current UTC timestamp generation.
# - Timezone normalization.
# - ISO 8601 timestamp parsing.
# - Exact integer microsecond conversion.
# - Timestamp restoration from database storage.
# - Rejection of ambiguous timezone-naive timestamps.
#
# Future integration:
# - Market data freshness validation.
# - Market data latency measurement.
# - Trading signal expiration.
# - Experimental 20-second predictions.
# - Economic event monitoring.
# - Backtesting and trading activity auditing.
# ============================================================

import re

from datetime import datetime, timedelta, timezone


# Unix epoch used as the common timestamp reference.
UNIX_EPOCH = datetime(
    1970, 1, 1, tzinfo=timezone.utc
)

MICROSECONDS_PER_SECOND = 1_000_000
SECONDS_PER_DAY = 86_400


def utc_now() -> datetime:
    """Return the current timezone-aware UTC timestamp."""

    return datetime.now(timezone.utc)


def ensure_utc(value: datetime) -> datetime:
    """Normalize a timezone-aware datetime to UTC."""

    if not isinstance(value, datetime):
        raise TypeError(
            "Timestamp must be a datetime object."
        )

    if (
        value.tzinfo is None
        or value.utcoffset() is None
    ):
        raise ValueError(
            "Timestamp must contain timezone information."
        )

    return value.astimezone(timezone.utc)


def parse_iso_timestamp(value: str) -> datetime:
    """Parse an ISO timestamp without silent precision loss."""

    if not isinstance(value, str):
        raise TypeError("ISO timestamp must be a string.")

    # Validate fractional components before Python's datetime
    # parser can silently truncate them to six decimal places.
    #
    # Both decimal point and decimal comma are supported.
    # Additional trailing zeros are safe because they do not
    # change the actual timestamp value.

    for fraction in re.findall(r"[.,]([0-9]+)", value):

        if len(fraction) > 6 and any(
            digit != "0" for digit in fraction[6:]
        ):

            raise ValueError(
                "Timestamp precision exceeds microsecond "
                "resolution; conversion would lose information."
            )

    try:

        parsed = datetime.fromisoformat(value)

    except ValueError as error:

        raise ValueError(
            "Invalid ISO 8601 timestamp."
        ) from error

    # Reject timezone-naive timestamps and normalize all
    # supported timezone offsets to UTC.

    return ensure_utc(parsed)



def datetime_to_epoch_microseconds(
    value: datetime,
) -> int:
    """Convert a timezone-aware datetime to exact microseconds."""

    normalized = ensure_utc(value)

    difference = normalized - UNIX_EPOCH

    # Use integer arithmetic instead of floating-point
    # timestamp calculations to preserve exact precision.
    return (
        difference.days
        * SECONDS_PER_DAY
        * MICROSECONDS_PER_SECOND
        + difference.seconds
        * MICROSECONDS_PER_SECOND
        + difference.microseconds
    )


def epoch_microseconds_to_datetime(
    value: int,
) -> datetime:
    """Restore a timezone-aware UTC datetime."""

    if type(value) is not int:
        raise TypeError(
            "Epoch microseconds must be an integer."
        )

    try:
        return UNIX_EPOCH + timedelta(
            microseconds=value
        )

    except OverflowError as error:
        raise ValueError(
            "Timestamp exceeds supported datetime range."
        ) from error


def utc_now_microseconds() -> int:
    """Return the current UTC timestamp as integer microseconds."""

    return datetime_to_epoch_microseconds(
        utc_now()
    )


def format_utc_timestamp(value: datetime) -> str:
    """Return a standardized UTC ISO 8601 timestamp."""

    return ensure_utc(value).isoformat(
        timespec="microseconds"
    ).replace("+00:00", "Z")
