# ============================================================
# TradePulse - Market Candle Database Model
# ============================================================
#
# Purpose:
# Store historical and developing OHLCV market candles using
# exact financial values and UTC microsecond timestamps.
#
# OHLCV:
# O = Open price
# H = High price
# L = Low price
# C = Close price
# V = Volume, when available
#
# Future integration:
# - EMA, RSI, MACD and other technical indicators
# - Support and resistance zones
# - Fair Value Gap detection
# - Candlestick pattern recognition
# - Multi-timeframe strategy analysis
# - AI/ML prediction research
# - Backtesting and paper trading
#
# Important:
# Incomplete candles must not be treated as finalized candles.
# Market data availability and trading eligibility are validated
# separately by the data quality and decision engines.
# ============================================================

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    false,
)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.time_utils import utc_now_microseconds
from app.database.base import Base
from app.models.asset import Asset


class MarketCandle(Base):
    """Store exact OHLCV market candle observations."""

    __tablename__ = "market_candles"

    # --------------------------------------------------------
    # Database-level integrity constraints.
    # --------------------------------------------------------

    __table_args__ = (

        # Prevent duplicate candles for the same provider,
        # instrument, timeframe, price basis and opening time.

        UniqueConstraint(
            "provider",
            "asset_id",
            "provider_symbol",
            "timeframe_seconds",
            "price_basis",
            "open_timestamp",
            name="uq_market_candles_provider_interval",
        ),

        # Validate market data provider information.

        CheckConstraint(
            "length(trim(provider)) BETWEEN 1 AND 100",
            name="valid_provider",
        ),

        CheckConstraint(
            "length(trim(provider_symbol)) BETWEEN 1 AND 100",
            name="valid_provider_symbol",
        ),

        # Support configurable fixed-duration candle intervals.

        CheckConstraint(
            "timeframe_seconds > 0 "
            "AND timeframe_seconds = "
            "CAST(timeframe_seconds AS INTEGER)",
            name="valid_timeframe",
        ),

        # Keep bid, ask, midpoint and last-price candles separate.

        CheckConstraint(
            "price_basis IN ('BID', 'ASK', 'MID', 'LAST')",
            name="valid_price_basis",
        ),

        # Preserve exact scaled integer financial values.

        CheckConstraint(
            "open_price = CAST(open_price AS BIGINT)",
            name="valid_open_price",
        ),

        CheckConstraint(
            "high_price = CAST(high_price AS BIGINT)",
            name="valid_high_price",
        ),

        CheckConstraint(
            "low_price = CAST(low_price AS BIGINT)",
            name="valid_low_price",
        ),

        CheckConstraint(
            "close_price = CAST(close_price AS BIGINT)",
            name="valid_close_price",
        ),

        # Validate the mathematical relationships between
        # opening, closing, highest and lowest prices.

        CheckConstraint(
            "high_price >= open_price",
            name="high_above_open",
        ),

        CheckConstraint(
            "high_price >= close_price",
            name="high_above_close",
        ),

        CheckConstraint(
            "low_price <= open_price",
            name="low_below_open",
        ),

        CheckConstraint(
            "low_price <= close_price",
            name="low_below_close",
        ),

        CheckConstraint(
            "high_price >= low_price",
            name="high_above_low",
        ),

        # Volume may be unavailable for some instruments.

        CheckConstraint(
            "volume IS NULL OR "
            "(volume >= 0 AND volume = CAST(volume AS BIGINT))",
            name="valid_volume",
        ),

        # Trade volume and tick volume are not equivalent.

        CheckConstraint(
            "volume_type IN ('TRADE', 'TICK', 'UNKNOWN')",
            name="valid_volume_type",
        ),

        CheckConstraint(
            "volume IS NOT NULL OR volume_type = 'UNKNOWN'",
            name="missing_volume_type",
        ),

        # Tick count is separate from reported trading volume.

        CheckConstraint(
            "tick_count IS NULL OR "
            "(tick_count >= 0 "
            "AND tick_count = CAST(tick_count AS BIGINT))",
            name="valid_tick_count",
        ),

        # Preserve historical price and quantity precision.

        CheckConstraint(
            "price_precision BETWEEN 0 AND 18 "
            "AND price_precision = "
            "CAST(price_precision AS INTEGER)",
            name="valid_price_precision",
        ),

        CheckConstraint(
            "quantity_precision BETWEEN 0 AND 18 "
            "AND quantity_precision = "
            "CAST(quantity_precision AS INTEGER)",
            name="valid_quantity_precision",
        ),

        # Validate UTC microsecond timestamp boundaries.

        CheckConstraint(
            "open_timestamp = CAST(open_timestamp AS BIGINT) "
            "AND open_timestamp BETWEEN "
            "-62135596800000000 AND 253402300799999999",
            name="valid_open_timestamp",
        ),

        CheckConstraint(
            "end_timestamp = CAST(end_timestamp AS BIGINT) "
            "AND end_timestamp BETWEEN "
            "-62135596800000000 AND 253402300799999999",
            name="valid_end_timestamp",
        ),

        CheckConstraint(
            "received_timestamp = "
            "CAST(received_timestamp AS BIGINT) "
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

        CheckConstraint(
            "updated_at = CAST(updated_at AS BIGINT) "
            "AND updated_at BETWEEN "
            "-62135596800000000 AND 253402300799999999",
            name="valid_updated_at",
        ),

        # Candle intervals use:
        # [open_timestamp, end_timestamp)
        #
        # Opening boundary is inclusive.
        # Ending boundary is exclusive.

        CheckConstraint(
            "end_timestamp > open_timestamp",
            name="valid_interval_order",
        ),

        # Fixed-duration candles must match their timeframe.
        # Session-based candles will be handled separately.

        CheckConstraint(
            "(end_timestamp - open_timestamp) % 1000000 = 0 "
            "AND (end_timestamp - open_timestamp) / 1000000 "
            "= timeframe_seconds",
            name="valid_interval_duration",
        ),

        # Explicit Boolean integrity for SQLite.

        CheckConstraint(
            "is_closed IN (false, true)",
            name="valid_closed_status",
        ),

        # ----------------------------------------------------
        # Database indexes for efficient historical analysis.
        # ----------------------------------------------------

        Index(
            "ix_market_candles_asset_timeframe_time",
            "asset_id",
            "timeframe_seconds",
            "open_timestamp",
        ),

        Index(
            "ix_market_candles_provider_asset_time",
            "provider",
            "asset_id",
            "open_timestamp",
        ),

        Index(
            "ix_market_candles_asset_closed_time",
            "asset_id",
            "timeframe_seconds",
            "is_closed",
            "open_timestamp",
        ),

        Index(
            "ix_market_candles_received_time",
            "received_timestamp",
        ),
    )

    # --------------------------------------------------------
    # Primary key and asset relationship.
    # --------------------------------------------------------

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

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

    # --------------------------------------------------------
    # Candle duration and price source.
    # --------------------------------------------------------

    timeframe_seconds: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    price_basis: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
    )

    # --------------------------------------------------------
    # Exact OHLC financial values.
    #
    # Prices are stored as scaled integers rather than floats.
    # Negative prices remain possible for applicable markets.
    # --------------------------------------------------------

    open_price: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    high_price: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    low_price: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    close_price: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    # --------------------------------------------------------
    # Volume and market activity.
    #
    # Missing volume must not be fabricated or replaced
    # automatically with zero.
    # --------------------------------------------------------

    volume: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    volume_type: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default="UNKNOWN",
        server_default="UNKNOWN",
    )

    tick_count: Mapped[int | None] = mapped_column(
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
    # UTC candle timestamps in epoch microseconds.
    # --------------------------------------------------------

    open_timestamp: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    end_timestamp: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    received_timestamp: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    # --------------------------------------------------------
    # Candle completion status.
    #
    # False = developing candle
    # True  = reported completed candle
    #
    # Completion alone does not establish data reliability.
    # --------------------------------------------------------

    is_closed: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=false(),
    )

    # --------------------------------------------------------
    # Database record lifecycle timestamps.
    # --------------------------------------------------------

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
