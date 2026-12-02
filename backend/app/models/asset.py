# ============================================================
# TradePulse - Extensible Financial Asset Registry
# ============================================================
# Purpose:
# Maintain a centralized registry of financial instruments
# connected to dynamically configurable asset categories.
#
# Current implementation:
# - Dynamic asset category relationships.
# - Unique instrument and exchange combinations.
# - Configurable price and quantity precision.
# - Active and inactive instrument management.
# - UTC creation and modification timestamps.
# - Database-level integrity constraints.
#
# Future integration:
# - Multiple market data providers.
# - International financial markets.
# - Technical indicators and trading strategies.
# - AI predictions and early warnings.
# - Instrument-specific risk management.
# - BUY, SELL, HOLD and EXIT signals.
# ============================================================


from sqlalchemy import (
    Boolean,
    CheckConstraint,
    BigInteger,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    true,
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)

from app.core.time_utils import utc_now_microseconds
from app.database.base import Base
from app.models.asset_category import AssetCategory




class Asset(Base):
    """Registry of financial instruments monitored by TradePulse."""

    __tablename__ = "assets"

    # Database-level integrity constraints.
    __table_args__ = (

        # Protect timestamp and Boolean storage.
        CheckConstraint(
            'created_at = CAST(created_at AS BIGINT) AND created_at BETWEEN -62135596800000000 AND 253402300799999999',
            name='valid_created_at',
        ),
        CheckConstraint(
            'updated_at = CAST(updated_at AS BIGINT) AND updated_at BETWEEN -62135596800000000 AND 253402300799999999',
            name='valid_updated_at',
        ),
        CheckConstraint(
            'is_active IN (false, true)',
            name='valid_active_status',
        ),
        UniqueConstraint(
            "symbol",
            "exchange",
            name="uq_assets_symbol_exchange",
        ),
        CheckConstraint(
            "length(trim(symbol)) BETWEEN 1 AND 50",
            name="valid_symbol_length",
        ),
        CheckConstraint(
            "symbol = upper(trim(symbol))",
            name="normalized_symbol",
        ),
        CheckConstraint(
            "length(trim(name)) BETWEEN 1 AND 150",
            name="valid_name_length",
        ),
        CheckConstraint(
            "length(trim(exchange)) BETWEEN 1 AND 50",
            name="valid_exchange_length",
        ),
        CheckConstraint(
            "exchange = upper(trim(exchange))",
            name="normalized_exchange",
        ),
        CheckConstraint(
            "price_precision BETWEEN 0 AND 18 "
            "AND price_precision = CAST(price_precision AS INTEGER)",
            name="valid_price_precision",
        ),
        CheckConstraint(
            "quantity_precision BETWEEN 0 AND 18 "
            "AND quantity_precision = CAST(quantity_precision AS INTEGER)",
            name="valid_quantity_precision",
        ),
        CheckConstraint(
            "base_currency IS NULL OR "
            "length(trim(base_currency)) BETWEEN 1 AND 20",
            name="valid_base_currency",
        ),
        CheckConstraint(
            "quote_currency IS NULL OR "
            "length(trim(quote_currency)) BETWEEN 1 AND 20",
            name="valid_quote_currency",
        ),
    )

    # Internal unique database identifier.
    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    # Reference a dynamically registered asset category.
    # Prevent deletion of categories that still have assets.
    category_id: Mapped[int] = mapped_column(
        ForeignKey(
            "asset_categories.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    # ORM relationship for convenient category access.
    category: Mapped[AssetCategory] = relationship()

    # Instrument identification.
    symbol: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    exchange: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    # Optional currency or underlying asset information.
    base_currency: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    quote_currency: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    # Instrument-specific precision configuration.
    price_precision: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    quantity_precision: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    # Monitoring status, not permission to trade.
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=true(),
    )

    # Record creation and modification timestamps.
    # Stored as UTC microseconds since the Unix epoch.
    # BigInteger supports exact 64-bit timestamp storage.
    created_at: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        default=utc_now_microseconds,
    )

    updated_at: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        default=utc_now_microseconds,
        onupdate=utc_now_microseconds,
    )
