# ============================================================
# TradePulse - Financial Precision Unit Tests
# ============================================================
# Purpose:
# Verify exact financial value conversion, storage boundaries,
# input validation and protection against unintended rounding.
#
# Safety:
# Database tests use isolated in-memory SQLite databases.
# No application database records are modified.
#
# Future integration:
# Protect financial values used by market data, trading signals,
# stop-loss levels, position sizing, profit/loss calculations
# and risk management.
# ============================================================

from decimal import Decimal, localcontext

import pytest

from sqlalchemy import text

from app.database.session import create_database_engine

from app.core.financial_precision import (
    SQLITE_INTEGER_MIN,
    SQLITE_INTEGER_MAX,
    validate_precision,
    validate_scaled_integer,
    to_decimal,
    decimal_to_scaled_int,
    scaled_int_to_decimal,
)


# ------------------------------------------------------------
# Exact financial value conversion tests.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "value, precision, expected",
    [
        ("4250.125", 3, 4250125),
        ("1.08542", 5, 108542),
        ("98500.25", 2, 9850025),
        ("245.75", 2, 24575),
        ("1525.45", 2, 152545),
        ("0.00012345", 8, 12345),
        ("-125.75", 2, -12575),
        ("0.00", 2, 0),
        (125, 2, 12500),
        (Decimal("12.345"), 3, 12345),
    ],
)
def test_exact_financial_conversion(
    value, precision, expected
):
    """Verify exact conversion and restoration."""

    stored = decimal_to_scaled_int(
        value, precision
    )

    restored = scaled_int_to_decimal(
        stored, precision
    )

    assert stored == expected
    assert restored == Decimal(value)


# ------------------------------------------------------------
# Invalid financial input protection.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "value",
    [0.1, True, False, None, [], {}],
)
def test_invalid_input_type(value):
    """Reject unsupported financial input types."""

    with pytest.raises(TypeError):
        to_decimal(value)


@pytest.mark.parametrize(
    "value",
    [
        "NaN",
        "sNaN",
        "Infinity",
        "-Infinity",
        "invalid",
        "",
    ],
)
def test_invalid_decimal_values(value):
    """Reject malformed and nonfinite financial values."""

    with pytest.raises(ValueError):
        to_decimal(value)


# ------------------------------------------------------------
# Precision configuration tests.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "precision",
    [-1, 19, 100],
)
def test_invalid_precision_range(precision):
    """Reject unsupported decimal precision."""

    with pytest.raises(ValueError):
        validate_precision(precision)


@pytest.mark.parametrize(
    "precision",
    [True, False, 2.5, "2", None],
)
def test_invalid_precision_type(precision):
    """Reject noninteger precision configuration."""

    with pytest.raises(TypeError):
        validate_precision(precision)


@pytest.mark.parametrize(
    "precision",
    [0, 1, 2, 8, 18],
)
def test_valid_precision(precision):
    """Accept supported precision configurations."""

    validate_precision(precision)


@pytest.mark.parametrize(
    "value, precision",
    [
        ("1.123", 2),
        ("0.000000001", 8),
        ("-1.123", 2),
        ("1.5", 0),
    ],
)
def test_excess_precision_rejection(value, precision):
    """Reject values requiring implicit rounding."""

    with pytest.raises(ValueError):
        decimal_to_scaled_int(value, precision)


# ------------------------------------------------------------
# SQLite integer boundary protection.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "value",
    [
        SQLITE_INTEGER_MIN,
        SQLITE_INTEGER_MAX,
    ],
)
def test_sqlite_integer_boundaries(value):
    """Verify both signed integer storage boundaries."""

    assert decimal_to_scaled_int(value, 0) == value

    assert scaled_int_to_decimal(
        value, 0
    ) == Decimal(value)


@pytest.mark.parametrize(
    "value",
    [
        SQLITE_INTEGER_MAX + 1,
        SQLITE_INTEGER_MIN - 1,
    ],
)
def test_sqlite_integer_overflow(value):
    """Reject values exceeding signed integer capacity."""

    with pytest.raises(OverflowError):
        decimal_to_scaled_int(value, 0)

    with pytest.raises(OverflowError):
        validate_scaled_integer(value)

    with pytest.raises(OverflowError):
        scaled_int_to_decimal(value, 0)


@pytest.mark.parametrize(
    "value",
    [True, False, 1.5, "100"],
)
def test_invalid_scaled_integer_type(value):
    """Reject noninteger stored financial values."""

    with pytest.raises(TypeError):
        scaled_int_to_decimal(value, 2)


# ------------------------------------------------------------
# Financial representation edge cases.
# ------------------------------------------------------------

def test_trailing_zeros():
    """Accept extra trailing zeros without rounding."""

    assert decimal_to_scaled_int(
        "12.34000", 2
    ) == 1234


def test_scientific_notation():
    """Support exact scientific notation."""

    assert decimal_to_scaled_int(
        "1.25E-6", 8
    ) == 125


def test_maximum_decimal_precision():
    """Verify exact representation at 18 decimal places."""

    value = "0.123456789012345678"

    stored = decimal_to_scaled_int(value, 18)

    assert stored == 123456789012345678

    assert scaled_int_to_decimal(
        stored, 18
    ) == Decimal(value)


def test_zero_at_maximum_precision():
    """Preserve zero at the maximum supported precision."""

    assert decimal_to_scaled_int(
        "0.000000000000000000", 18
    ) == 0


def test_negative_zero():
    """Normalize negative zero to stored integer zero."""

    assert decimal_to_scaled_int(
        "-0.00", 2
    ) == 0


def test_scaled_value_overflow():
    """Reject overflow caused by decimal scaling."""

    with pytest.raises(OverflowError):
        decimal_to_scaled_int("10", 18)


def test_extreme_positive_exponent():
    """Reject oversized values before integer expansion."""

    with pytest.raises(OverflowError):
        decimal_to_scaled_int("1E+1000000", 2)


def test_extreme_negative_exponent():
    """Reject values below supported decimal precision."""

    with pytest.raises(ValueError):
        decimal_to_scaled_int("1E-1000000", 18)


def test_decimal_context_independence():
    """Prevent context-dependent conversion rounding."""

    with localcontext() as context:

        context.prec = 5

        stored = decimal_to_scaled_int(
            "123456.789", 3
        )

        restored = scaled_int_to_decimal(
            stored, 3
        )

        assert stored == 123456789
        assert restored == Decimal("123456.789")


def test_restored_decimal_scale():
    """Verify restoration preserves configured scale."""

    restored = scaled_int_to_decimal(123400, 4)

    assert str(restored) == "12.3400"

    assert restored.as_tuple().exponent == -4


# ------------------------------------------------------------
# Actual SQLite storage verification.
# ------------------------------------------------------------

def test_sqlite_financial_storage_round_trip():
    """Verify exact financial storage and retrieval."""

    engine = create_database_engine(
        "sqlite:///:memory:"
    )

    try:
        original = Decimal("4250.125")

        precision = 3

        stored = decimal_to_scaled_int(
            original, precision
        )

        with engine.begin() as connection:

            connection.execute(
                text(
                    "CREATE TABLE financial_test ("
                    "id INTEGER PRIMARY KEY, "
                    "price INTEGER NOT NULL, "
                    "precision INTEGER NOT NULL)"
                )
            )

            connection.execute(
                text(
                    "INSERT INTO financial_test "
                    "(price, precision) "
                    "VALUES (:price, :precision)"
                ),
                {
                    "price": stored,
                    "precision": precision,
                },
            )

            result = connection.execute(
                text(
                    "SELECT price, precision, "
                    "typeof(price) AS storage_type "
                    "FROM financial_test"
                )
            ).one()

            assert result.storage_type == "integer"

            assert type(result.price) is int

            restored = scaled_int_to_decimal(
                result.price,
                result.precision,
            )

            assert restored == original

    finally:
        engine.dispose()
