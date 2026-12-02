# ============================================================
# TradePulse - Database Model Foundation Unit Tests
# ============================================================
# Purpose:
# Verify shared ORM metadata, database constraint naming
# and actual database integrity enforcement.
#
# Safety:
# All test tables use isolated metadata and an in-memory
# SQLite database. Application tables are not modified.
#
# Future integration:
# Protect market data, trading signals, predictions,
# risk assessments and financial transaction records.
# ============================================================

import pytest

from sqlalchemy import (
    MetaData,
    Table,
    Column,
    Integer,
    String,
    CheckConstraint,
    ForeignKey,
    UniqueConstraint,
    Index,
    inspect,
    select,
)

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase

from app.database.base import (
    Base,
    metadata,
    NAMING_CONVENTION,
)

from app.database.session import create_database_engine


@pytest.fixture
def test_schema():
    """Create isolated test table definitions."""

    test_metadata = MetaData(
        naming_convention=NAMING_CONVENTION
    )

    assets = Table(
        "test_assets",
        test_metadata,
        Column("id", Integer, primary_key=True),
        Column("symbol", String(20), nullable=False),
        UniqueConstraint("symbol"),
    )

    prices = Table(
        "test_prices",
        test_metadata,
        Column("id", Integer, primary_key=True),
        Column(
            "asset_id",
            Integer,
            ForeignKey("test_assets.id"),
            nullable=False,
        ),
        Column("price", Integer, nullable=False),
        CheckConstraint(
            "price > 0",
            name="positive_price",
        ),
    )

    Index(None, prices.c.asset_id)

    return test_metadata, assets, prices


@pytest.fixture
def database(test_schema):
    """Create an isolated temporary database schema."""

    test_metadata, assets, prices = test_schema

    engine = create_database_engine(
        "sqlite:///:memory:"
    )

    try:
        test_metadata.create_all(engine)
        yield engine, assets, prices
    finally:
        engine.dispose()


def test_declarative_base():
    """Verify the shared SQLAlchemy declarative base."""

    assert issubclass(Base, DeclarativeBase)


def test_shared_metadata():
    """Verify centralized database metadata."""

    assert isinstance(metadata, MetaData)
    assert Base.metadata is metadata


def test_naming_conventions():
    """Verify all required naming conventions."""

    assert set(NAMING_CONVENTION) == {
        "ix", "uq", "ck", "fk", "pk"
    }

    assert metadata.naming_convention == NAMING_CONVENTION


def test_primary_key_naming(test_schema):
    """Verify primary key constraint naming."""

    _, assets, prices = test_schema

    assert assets.primary_key.name == "pk_test_assets"
    assert prices.primary_key.name == "pk_test_prices"


def test_unique_constraint_naming(test_schema):
    """Verify unique constraint naming."""

    _, assets, _ = test_schema

    constraints = [
        constraint
        for constraint in assets.constraints
        if isinstance(constraint, UniqueConstraint)
    ]

    assert len(constraints) == 1
    assert constraints[0].name == "uq_test_assets_symbol"


def test_foreign_key_naming(test_schema):
    """Verify foreign key constraint naming."""

    _, _, prices = test_schema

    constraints = list(prices.foreign_key_constraints)

    assert len(constraints) == 1

    assert constraints[0].name == (
        "fk_test_prices_asset_id_test_assets"
    )


def test_check_constraint_naming(test_schema):
    """Verify check constraint naming."""

    _, _, prices = test_schema

    constraints = [
        constraint
        for constraint in prices.constraints
        if isinstance(constraint, CheckConstraint)
    ]

    assert len(constraints) == 1

    assert constraints[0].name == (
        "ck_test_prices_positive_price"
    )


def test_index_naming(test_schema):
    """Verify consistent index naming."""

    _, _, prices = test_schema

    indexes = list(prices.indexes)

    assert len(indexes) == 1
    assert indexes[0].name == "ix_test_prices_asset_id"


def test_temporary_table_creation(database):
    """Verify physical database table creation."""

    engine, _, _ = database

    tables = inspect(engine).get_table_names()

    assert set(tables) == {
        "test_assets",
        "test_prices",
    }


def test_unique_constraint_enforcement(database):
    """Reject duplicate asset symbols."""

    engine, assets, _ = database

    with engine.begin() as connection:
        connection.execute(
            assets.insert().values(
                id=1,
                symbol="XAUUSD",
            )
        )

    with pytest.raises(IntegrityError):
        with engine.begin() as connection:
            connection.execute(
                assets.insert().values(
                    id=2,
                    symbol="XAUUSD",
                )
            )

    with engine.connect() as connection:
        records = connection.execute(
            select(assets)
        ).all()

        assert len(records) == 1


def test_foreign_key_enforcement(database):
    """Reject prices referencing nonexistent assets."""

    engine, _, prices = database

    with pytest.raises(IntegrityError):
        with engine.begin() as connection:
            connection.execute(
                prices.insert().values(
                    id=1,
                    asset_id=999,
                    price=2500,
                )
            )

    with engine.connect() as connection:
        records = connection.execute(
            select(prices)
        ).all()

        assert records == []


def test_check_constraint_enforcement(database):
    """Reject invalid negative market prices."""

    engine, assets, prices = database

    with engine.begin() as connection:
        connection.execute(
            assets.insert().values(
                id=1,
                symbol="XAUUSD",
            )
        )

    with pytest.raises(IntegrityError):
        with engine.begin() as connection:
            connection.execute(
                prices.insert().values(
                    id=1,
                    asset_id=1,
                    price=-100,
                )
            )

    # Verify that a valid price is accepted.
    with engine.begin() as connection:
        connection.execute(
            prices.insert().values(
                id=2,
                asset_id=1,
                price=2500,
            )
        )

    with engine.connect() as connection:
        result = connection.execute(
            select(prices.c.price)
        ).scalar_one()

        assert result == 2500
