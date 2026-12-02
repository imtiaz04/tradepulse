# ============================================================
# TradePulse - Market Tick Database Model
# ============================================================
# Purpose:
# Store individual market price updates from different
# financial instruments and market data providers.
#
# Financial accuracy:
# Prices and quantities are stored as scaled integers.
# Each record preserves its original decimal precision.
#
# Timestamp accuracy:
# All timestamps use UTC microseconds since the Unix epoch.
#
# Future integration:
# Market data providers, data quality validation, candle
# generation, technical indicators, trading strategies,
# predictions, risk management and trading alerts.
# ============================================================

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.time_utils import utc_now_microseconds
from app.database.base import Base
from app.models.asset import Asset


class MarketTick(Base):

    """Store an individual provider market price update."""

    __tablename__ = "market_ticks"

    # --------------------------------------------------------
    # Database constraints and query indexes.
    # --------------------------------------------------------

    __table_args__ = (

        # Prevent duplicate events when a provider supplies
        # a reliable unique event identifier.

        UniqueConstraint(
            "provider",
            "asset_id",
            "provider_symbol",
            "provider_tick_id",
            name="uq_market_ticks_provider_event",
        ),

        # Validate provider identification.

        CheckConstraint(
            "length(trim(provider)) BETWEEN 1 AND 100",
            name="valid_provider",
        ),

        CheckConstraint(
            "length(trim(provider_symbol)) BETWEEN 1 AND 100",
            name="valid_provider_symbol",
        ),

        CheckConstraint(
            "provider_tick_id IS NULL OR "
            "length(trim(provider_tick_id)) BETWEEN 1 AND 255",
            name="valid_provider_tick_id",
        ),

        # Require at least one actual reported price.
        # Missing prices must not be fabricated.

        CheckConstraint(
            "bid_price IS NOT NULL OR "
            "ask_price IS NOT NULL OR "
            "last_price IS NOT NULL",
            name="price_information_required",
        ),

        # Financial values must be stored as whole scaled
        # integers, even when SQLite permits flexible typing.

        CheckConstraint(
            "bid_price IS NULL OR "
            "bid_price = CAST(bid_price AS BIGINT)",
            name="valid_bid_price",
        ),

        CheckConstraint(
            "ask_price IS NULL OR "
            "ask_price = CAST(ask_price AS BIGINT)",
            name="valid_ask_price",
        ),

        CheckConstraint(
            "last_price IS NULL OR "
            "last_price = CAST(last_price AS BIGINT)",
            name="valid_last_price",
        ),

        # Reported volume must be nonnegative.

        CheckConstraint(
            "volume IS NULL OR "
            "(volume >= 0 AND "
            "volume = CAST(volume AS BIGINT))",
            name="valid_volume",
        ),

        # Preserve valid decimal precision for every record.

        CheckConstraint(
            "price_precision BETWEEN 0 AND 18 AND "
            "price_precision = CAST(price_precision AS INTEGER)",
            name="valid_price_precision",
        ),

        CheckConstraint(
            "quantity_precision BETWEEN 0 AND 18 AND "
            "quantity_precision = CAST(quantity_precision AS INTEGER)",
            name="valid_quantity_precision",
        ),

        # Validate timestamp storage as whole microseconds
        # within Python's supported UTC datetime range.

        CheckConstraint(
            "event_timestamp = CAST(event_timestamp AS BIGINT) "
            "AND event_timestamp BETWEEN "
            "-62135596800000000 AND 253402300799999999",
            name="valid_event_timestamp",
        ),

        CheckConstraint(
            "received_timestamp = CAST(received_timestamp AS BIGINT) "
            "AND received_timestamp BETWEEN "
            "-62135596800000000 AND 253402300799999999",
            name="valid_received_timestamp",
        ),

        CheckConstraint(
            "created_at = CAST(created_at AS BIGINT) "
            "AND created_at BETWEEN "
            "-62135596800000000 AND 253402300799999999",
            name="valid_created_at",
        ),

        # Optimize chronological market data queries.

        Index(
            "ix_market_ticks_asset_event_time",
            "asset_id",
            "event_timestamp",
        ),

        Index(
            "ix_market_ticks_provider_asset_event_time",
            "provider",
            "asset_id",
            "event_timestamp",
        ),

        Index(
            "ix_market_ticks_received_time",
            "received_timestamp",
        ),
    )

    # --------------------------------------------------------
    # Internal record identifier.
    # --------------------------------------------------------

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    # --------------------------------------------------------
    # Associated financial instrument.
    # --------------------------------------------------------

    asset_id: Mapped[int] = mapped_column(
        ForeignKey(
            "assets.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    asset: Mapped[Asset] = relationship()

    # --------------------------------------------------------
    # Market data provider identification.
    # --------------------------------------------------------

    provider: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    provider_symbol: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    provider_tick_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    # --------------------------------------------------------
    # Exact scaled financial values.
    #
    # Negative prices are intentionally not prohibited at
    # this generic storage layer. Instrument-specific price
    # validation will be handled by the data quality engine.
    # --------------------------------------------------------

    bid_price: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    ask_price: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    last_price: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    volume: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    # --------------------------------------------------------
    # Historical financial precision.
    # --------------------------------------------------------

    price_precision: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    quantity_precision: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    # --------------------------------------------------------
    # UTC timestamps stored as integer microseconds.
    #
    # Event and receipt timestamps must be supplied by the
    # ingestion layer. They must not be fabricated.
    # --------------------------------------------------------

    event_timestamp: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    received_timestamp: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    created_at: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        default=utc_now_microseconds,
    )
