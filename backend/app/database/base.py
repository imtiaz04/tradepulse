# ============================================================
# TradePulse - Database Model Foundation
# ============================================================
# Purpose:
# Provide a common SQLAlchemy declarative base and metadata
# configuration for all TradePulse database models.
#
# Current implementation:
# - Centralized database metadata.
# - Consistent database constraint naming.
# - Shared declarative base for ORM models.
#
# Future integration:
# - Asset and market data models.
# - Trading strategies and technical indicators.
# - AI predictions and trading signals.
# - Risk management and trading history.
# - Alembic database migrations.
# ============================================================

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase


# Consistent constraint names make database migrations
# easier to manage, inspect and troubleshoot.

NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


# Shared metadata stores database table definitions,
# indexes and constraints registered by ORM models.

metadata = MetaData(
    naming_convention=NAMING_CONVENTION
)


class Base(DeclarativeBase):
    """Common declarative base for TradePulse database models."""

    metadata = metadata
