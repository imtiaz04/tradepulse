# ============================================================
# TradePulse - Central Database Model Registry
# ============================================================
#
# Purpose:
# Register all SQLAlchemy database models with the shared
# declarative Base metadata.
#
# Alembic imports this module before inspecting metadata
# and generating database migration revisions.
#
# Future integration:
# Add new database models here as TradePulse expands.
#
# Planned models include:
# - Market data quality events
# - Technical indicators and strategy results
# - Support and resistance zones
# - Fair Value Gaps
# - Order books and order flow
# - Whale monitoring
# - Liquidation intelligence
# - News and economic events
# - Predictions and early warnings
# - Trading signals and risk assessments
# - Paper trading and manual trade records
# - Audit logs and backtesting results
#
# Importing this module registers models only.
# It does not create tables or connect to a database.
# ============================================================

from app.models.asset_category import AssetCategory
from app.models.asset import Asset
from app.models.market_tick import MarketTick
from app.models.market_candle import MarketCandle


# Explicit registry of currently implemented models.
# Future database models will be added progressively.

REGISTERED_MODELS = (
    AssetCategory,
    Asset,
    MarketTick,
    MarketCandle,
)
