# ============================================================
# TradePulse - Asset Category and Registry Unit Tests
# ============================================================
# Purpose:
# Verify dynamic financial instrument registration,
# category expansion and database integrity constraints.
#
# Safety:
# All tests use isolated in-memory SQLite databases.
# No application database records are modified.
#
# Future integration:
# Protect instrument information used by market data,
# technical indicators, predictions, trading strategies
# and risk management modules.
# ============================================================

import pytest

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.base import Base
from app.database.session import create_database_engine
from app.models.asset_category import AssetCategory
from app.models.asset import Asset


@pytest.fixture
def database():
    """Provide an isolated database for asset model tests."""

    engine = create_database_engine("sqlite:///:memory:")

    try:
        Base.metadata.create_all(
            engine,
            tables=[
                AssetCategory.__table__,
                Asset.__table__,
            ],
        )

        with Session(engine) as session:
            yield session

    finally:
        engine.dispose()


@pytest.fixture
def category(database):
    """Register a sample precious metals category."""

    record = AssetCategory(
        code="METAL",
        name="Precious Metals",
    )

    database.add(record)
    database.commit()

    return record


def create_asset(category_id, **overrides):
    """Build a sample asset with optional field overrides."""

    values = {
        "category_id": category_id,
        "symbol": "XAUUSD",
        "name": "Gold / US Dollar",
        "exchange": "OTC",
        "base_currency": "XAU",
        "quote_currency": "USD",
        "price_precision": 3,
        "quantity_precision": 4,
    }

    values.update(overrides)

    return Asset(**values)


def assert_rejected(database, record):
    """Verify that an invalid database record is rejected."""

    database.add(record)

    with pytest.raises(IntegrityError):
        database.commit()

    database.rollback()


def test_category_creation(database, category):
    """Verify valid category registration."""

    assert category.id is not None
    assert category.code == "METAL"
    assert category.name == "Precious Metals"
    assert category.is_active is True


def test_dynamic_category_expansion(database, category):
    """Register a new category without schema changes."""

    new_category = AssetCategory(
        code="OPTIONS",
        name="Options Contracts",
    )

    database.add(new_category)
    database.commit()

    assert new_category.id is not None

    records = database.scalars(
        select(AssetCategory)
    ).all()

    assert len(records) == 2


def test_duplicate_category_rejection(database, category):
    """Reject duplicate category codes."""

    assert_rejected(
        database,
        AssetCategory(
            code="METAL",
            name="Duplicate Metals",
        ),
    )


def test_lowercase_category_rejection(database):
    """Reject nonstandard lowercase category codes."""

    assert_rejected(
        database,
        AssetCategory(
            code="forex",
            name="Foreign Exchange",
        ),
    )


def test_empty_category_code_rejection(database):
    """Reject empty category identifiers."""

    assert_rejected(
        database,
        AssetCategory(
            code="",
            name="Invalid Category",
        ),
    )


def test_empty_category_name_rejection(database):
    """Reject empty category names."""

    assert_rejected(
        database,
        AssetCategory(
            code="TEST",
            name="   ",
        ),
    )


def test_category_deactivation(database, category):
    """Disable a category without deleting it."""

    category_id = category.id

    category.is_active = False
    database.commit()

    record = database.get(
        AssetCategory,
        category_id,
    )

    assert record is not None
    assert record.is_active is False


def test_asset_creation(database, category):
    """Verify valid financial instrument registration."""

    asset = create_asset(category.id)

    database.add(asset)
    database.commit()

    assert asset.id is not None
    assert asset.symbol == "XAUUSD"
    assert asset.exchange == "OTC"
    assert asset.is_active is True


def test_category_relationship(database, category):
    """Verify asset-to-category relationships."""

    asset = create_asset(category.id)

    database.add(asset)
    database.commit()

    assert asset.category_id == category.id
    assert asset.category.code == "METAL"


def test_duplicate_instrument_rejection(database, category):
    """Reject duplicate symbol and exchange combinations."""

    category_id = category.id

    database.add(create_asset(category_id))
    database.commit()

    assert_rejected(
        database,
        create_asset(category_id),
    )


def test_same_symbol_different_exchanges(database, category):
    """Allow identical symbols on different markets."""

    database.add_all([
        create_asset(
            category.id,
            exchange="TEST_MARKET_A",
        ),
        create_asset(
            category.id,
            exchange="TEST_MARKET_B",
        ),
    ])

    database.commit()

    records = database.scalars(
        select(Asset).where(
            Asset.symbol == "XAUUSD"
        )
    ).all()

    assert len(records) == 2


def test_invalid_category_rejection(database):
    """Reject references to nonexistent categories."""

    assert_rejected(
        database,
        create_asset(999999),
    )


def test_category_deletion_protection(database, category):
    """Protect categories associated with instruments."""

    category_id = category.id

    asset = create_asset(category_id)

    database.add(asset)
    database.commit()

    asset_id = asset.id

    database.delete(category)

    with pytest.raises(IntegrityError):
        database.commit()

    database.rollback()

    assert database.get(
        AssetCategory,
        category_id,
    ) is not None

    assert database.get(
        Asset,
        asset_id,
    ) is not None


@pytest.mark.parametrize("precision", [-1, 19])
def test_invalid_price_precision(
    database, category, precision
):
    """Reject price precision outside the allowed range."""

    assert_rejected(
        database,
        create_asset(
            category.id,
            price_precision=precision,
        ),
    )


@pytest.mark.parametrize("precision", [-1, 19])
def test_invalid_quantity_precision(
    database, category, precision
):
    """Reject quantity precision outside the allowed range."""

    assert_rejected(
        database,
        create_asset(
            category.id,
            quantity_precision=precision,
        ),
    )


def test_lowercase_symbol_rejection(database, category):
    """Reject nonstandard lowercase instrument symbols."""

    assert_rejected(
        database,
        create_asset(
            category.id,
            symbol="xauusd",
        ),
    )


def test_empty_instrument_name_rejection(database, category):
    """Reject instruments with empty names."""

    assert_rejected(
        database,
        create_asset(
            category.id,
            name="   ",
        ),
    )


def test_instrument_deactivation(database, category):
    """Disable an instrument without deleting its record."""

    asset = create_asset(category.id)

    database.add(asset)
    database.commit()

    asset_id = asset.id

    asset.is_active = False
    database.commit()

    record = database.get(Asset, asset_id)

    assert record is not None
    assert record.is_active is False


def test_timestamp_creation(database, category):
    """Verify creation and modification timestamps."""

    asset = create_asset(category.id)

    database.add(asset)
    database.commit()

    assert asset.created_at is not None
    assert asset.updated_at is not None


def test_dynamic_instrument_expansion(database):
    """Register a future category and instrument dynamically."""

    new_category = AssetCategory(
        code="BOND",
        name="Bonds",
    )

    database.add(new_category)
    database.flush()

    new_asset = create_asset(
        new_category.id,
        symbol="TEST-BOND",
        name="Illustrative Bond Instrument",
        exchange="TEST",
        base_currency=None,
        quote_currency="USD",
        price_precision=4,
        quantity_precision=0,
    )

    database.add(new_asset)
    database.commit()

    assert new_asset.id is not None
    assert new_asset.category.code == "BOND"
    assert new_asset.symbol == "TEST-BOND"
