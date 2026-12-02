# ============================================================
# TradePulse - Dynamic Asset Category Model
# ============================================================
# Purpose:
# Maintain an extensible registry of financial asset categories
# without requiring database schema changes for every category.
#
# Current implementation:
# - Unique category identifiers.
# - Descriptive category names.
# - Optional category descriptions.
# - Active and inactive category management.
# - Database-level integrity constraints.
#
# Future integration:
# - Dynamic financial instrument registration.
# - Category-specific trading strategies.
# - Market data provider mapping.
# - Category-specific risk management.
# - International market expansion.
# ============================================================

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Integer,
    String,
    Text,
    true,
)

from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class AssetCategory(Base):
    """Extensible registry of financial asset categories."""

    __tablename__ = "asset_categories"

    # Database-level integrity constraints.
    __table_args__ = (

        # Protect timestamp and Boolean storage.
        CheckConstraint(
            'is_active IN (false, true)',
            name='valid_active_status',
        ),
        CheckConstraint(
            "length(trim(code)) BETWEEN 1 AND 30",
            name="valid_code_length",
        ),
        CheckConstraint(
            "code = upper(trim(code))",
            name="normalized_code",
        ),
        CheckConstraint(
            "length(trim(name)) BETWEEN 1 AND 100",
            name="valid_name_length",
        ),
    )

    # Internal unique database identifier.
    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    # Unique category code, such as METAL or FOREX.
    code: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        unique=True,
    )

    # Human-readable category name.
    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    # Optional explanation of the asset category.
    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # Allow categories to be disabled without deleting
    # their associated instruments or historical records.
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=true(),
    )
