# ============================================================
# TradePulse - Asset Financial Precision Constraint Tests
# ============================================================
# Purpose:
# Ensure financial instrument precision values are whole
# numbers between 0 and 18.
#
# Safety:
# All tests use isolated in-memory SQLite databases.
# The actual TradePulse database is not modified.
#
# Future integration:
# Market ticks, market candles, financial calculations,
# position sizing and trading risk management.
# ============================================================

import pytest

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.base import Base
from app.database.session import create_database_engine
from app.models.asset_category import AssetCategory
from app.models.asset import Asset


# ------------------------------------------------------------
# Create an isolated database for each test.
# ------------------------------------------------------------

@pytest.fixture
def database():

    engine = create_database_engine("sqlite:///:memory:")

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
# Create a sample financial asset category.
# ------------------------------------------------------------

@pytest.fixture
def category(database):

    category = AssetCategory(
        code="METAL",
        name="Precious Metals",
    )

    database.add(category)
    database.commit()

    return category


# ------------------------------------------------------------
# Create a sample asset with configurable precision.
# ------------------------------------------------------------

def create_asset(
    category_id,
    price_precision,
    quantity_precision,
):

    return Asset(
        category_id=category_id,
        symbol="XAUUSD",
        name="Gold / US Dollar",
        exchange="OTC",
        base_currency="XAU",
        quote_currency="USD",
        price_precision=price_precision,
        quantity_precision=quantity_precision,
    )


# ------------------------------------------------------------
# Verify valid whole-number precision values.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "price_precision,quantity_precision",
    [
        (2, 4),
        (0, 0),
        (18, 18),
        (0, 18),
        (18, 0),
    ],
)
def test_valid_precision(
    database,
    category,
    price_precision,
    quantity_precision,
):

    asset = create_asset(
        category.id,
        price_precision,
        quantity_precision,
    )

    database.add(asset)
    database.commit()
    database.refresh(asset)

    assert asset.price_precision == price_precision
    assert asset.quantity_precision == quantity_precision

    assert type(asset.price_precision) is int
    assert type(asset.quantity_precision) is int


# ------------------------------------------------------------
# Verify invalid fractional and out-of-range precision.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "price_precision,quantity_precision",
    [
        (2.5, 4),
        (2, 4.75),
        (2.5, 4.75),
        (-1, 4),
        (19, 4),
        (2, -1),
        (2, 19),
        (0.1, 4),
        (17.9, 4),
        (2, 17.9),
    ],
)
def test_invalid_precision(
    database,
    category,
    price_precision,
    quantity_precision,
):

    asset = create_asset(
        category.id,
        price_precision,
        quantity_precision,
    )

    database.add(asset)

    with pytest.raises(IntegrityError):

        database.commit()

    database.rollback()

    # Verify invalid records were not persisted.

    count = database.execute(
        text("SELECT COUNT(*) FROM assets")
    ).scalar_one()

    assert count == 0


# ------------------------------------------------------------
# Verify direct SQL cannot bypass precision constraints.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "price_precision,quantity_precision",
    [
        (2.5, 4),
        (2, 4.75),
        (2.5, 4.75),
    ],
)
def test_direct_sql_insert_rejected(
    database,
    category,
    price_precision,
    quantity_precision,
):

    with pytest.raises(IntegrityError):

        database.execute(
            text(
                """
                INSERT INTO assets (
                    category_id,
                    symbol,
                    name,
                    exchange,
                    price_precision,
                    quantity_precision,
                    created_at,
                    updated_at
                )
                VALUES (
                    :category_id,
                    'XAUUSD',
                    'Gold / US Dollar',
                    'OTC',
                    :price_precision,
                    :quantity_precision,
                    1796239048431429,
                    1796239048431429
                )
                """
            ),
            {
                "category_id": category.id,
                "price_precision": price_precision,
                "quantity_precision": quantity_precision,
            },
        )

    database.rollback()

    count = database.execute(
        text("SELECT COUNT(*) FROM assets")
    ).scalar_one()

    assert count == 0


# ------------------------------------------------------------
# Verify existing records cannot be updated with
# invalid fractional precision values.
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "field,value",
    [
        ("price_precision", 2.5),
        ("quantity_precision", 4.75),
    ],
)
def test_direct_sql_update_rejected(
    database,
    category,
    field,
    value,
):

    asset = create_asset(category.id, 2, 4)

    database.add(asset)
    database.commit()

    asset_id = asset.id

    # Field names come only from fixed test parameters.

    with pytest.raises(IntegrityError):

        database.execute(
            text(
                f"UPDATE assets "
                f"SET {field} = :value "
                f"WHERE id = :asset_id"
            ),
            {
                "value": value,
                "asset_id": asset_id,
            },
        )

    database.rollback()
    database.refresh(asset)

    # Verify the original valid configuration survives.

    assert asset.price_precision == 2
    assert asset.quantity_precision == 4
