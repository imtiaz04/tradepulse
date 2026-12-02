# ============================================================
# TradePulse - Financial Precision Utility
# ============================================================
# Purpose:
# Provide exact conversion between decimal financial values
# and scaled integers for reliable SQLite storage.
#
# Current implementation:
# - Exact decimal input validation.
# - Configurable precision from 0 to 18 decimal places.
# - Decimal-to-integer conversion.
# - Integer-to-decimal conversion.
# - SQLite signed integer overflow protection.
# - Rejection of implicit rounding and floating-point inputs.
#
# Future integration:
# - Market prices and trading quantities.
# - Stop-loss and take-profit calculations.
# - Profit and loss calculations.
# - Trading fees and position sizing.
# - Risk management and trading decision engines.
# ============================================================

from decimal import Decimal, InvalidOperation


MIN_PRECISION = 0
MAX_PRECISION = 18

# SQLite signed 64-bit integer storage boundaries.
SQLITE_INTEGER_MIN = -(2 ** 63)
SQLITE_INTEGER_MAX = (2 ** 63) - 1


def validate_precision(precision: int) -> None:
    """Validate the configured decimal precision."""

    if type(precision) is not int:
        raise TypeError("Precision must be an integer.")

    if not MIN_PRECISION <= precision <= MAX_PRECISION:
        raise ValueError(
            "Precision must be between 0 and 18."
        )


def to_decimal(value: Decimal | str | int) -> Decimal:
    """Convert supported input into an exact Decimal value."""

    if isinstance(value, bool):
        raise TypeError(
            "Boolean values are not financial values."
        )

    if not isinstance(value, (Decimal, str, int)):
        raise TypeError(
            "Financial values must be Decimal, string or integer."
        )

    try:
        result = Decimal(value)

    except InvalidOperation as error:
        raise ValueError(
            "Invalid financial decimal value."
        ) from error

    if not result.is_finite():
        raise ValueError(
            "Financial values must be finite."
        )

    return result


def validate_scaled_integer(value: int) -> None:
    """Validate SQLite signed integer storage boundaries."""

    if type(value) is not int:
        raise TypeError(
            "Scaled financial value must be an integer."
        )

    if not SQLITE_INTEGER_MIN <= value <= SQLITE_INTEGER_MAX:
        raise OverflowError(
            "Financial value exceeds SQLite integer capacity."
        )


def decimal_to_scaled_int(
    value: Decimal | str | int,
    precision: int,
) -> int:
    """Convert a financial decimal into an exact scaled integer."""

    validate_precision(precision)

    decimal_value = to_decimal(value)

    # Zero can be represented exactly at every supported scale.
    if decimal_value.is_zero():
        return 0

    # Use the Decimal tuple directly to avoid context-dependent
    # rounding during arithmetic.
    sign, digits, exponent = decimal_value.as_tuple()

    shift = exponent + precision

    if shift < 0:
        remove_count = -shift

        if (
            remove_count >= len(digits)
            or any(digits[-remove_count:])
        ):
            raise ValueError(
                "Financial value exceeds configured precision."
            )

        digits = digits[:-remove_count]
        shift = 0

    # Reject oversized values before constructing large integers.
    if len(digits) + shift > 19:
        raise OverflowError(
            "Financial value exceeds SQLite integer capacity."
        )

    coefficient = int(
        "".join(str(digit) for digit in digits)
    )

    scaled_value = coefficient * (10 ** shift)

    if sign:
        scaled_value = -scaled_value

    validate_scaled_integer(scaled_value)

    return scaled_value


def scaled_int_to_decimal(
    value: int,
    precision: int,
) -> Decimal:
    """Restore an exact Decimal from a stored scaled integer."""

    validate_precision(precision)
    validate_scaled_integer(value)

    sign = 1 if value < 0 else 0

    digits = tuple(
        int(digit) for digit in str(abs(value))
    )

    # Construct the Decimal directly to preserve exact precision.
    return Decimal(
        (sign, digits, -precision)
    )
