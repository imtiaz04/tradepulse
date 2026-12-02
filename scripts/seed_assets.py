# ============================================================
# TradePulse - Initial Asset Registration
# ============================================================
#
# Purpose:
# Register initial asset categories and configured instruments.
#
# Safety:
# Preserve existing records and prevent duplicate registration.
# All database changes are committed in a single transaction.
#
# Portability:
# Resolve project paths dynamically without personal paths.
#
# Future integration:
# Market data providers will supply verified instrument
# identifiers, precision, tick sizes and trading specifications.
# Initial precision values are provisional storage settings.
# ============================================================

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from sqlalchemy import select
from sqlalchemy.orm import Session

from alembic.config import Config
from alembic.script import ScriptDirectory
from alembic.migration import MigrationContext

from app.core.config import get_settings
from app.database.database_url import get_database_url
from app.database.session import create_database_engine

from app.models.asset_category import AssetCategory
from app.models.asset import Asset


# ------------------------------------------------------------
# Initial asset categories.
# Additional categories can be registered in future phases.
# Registration does not imply live trading support.
# ------------------------------------------------------------

INITIAL_CATEGORIES = {
    "METAL": "Precious Metals",
    "FOREX": "Foreign Exchange",
    "CRYPTO": "Cryptocurrency",
    "STOCK": "Individual Stocks",
    "ETF": "Exchange-Traded Funds",
    "INDEX": "Market Indices",
    "COMMODITY": "Commodities",
    "FUTURES": "Futures Contracts",
    "OPTION": "Options Contracts",
    "BOND": "Fixed Income",
}


# ------------------------------------------------------------
# Initial instrument definitions.
#
# Format:
# category, name, venue, base currency, quote currency,
# price precision, quantity precision.
#
# OTC and UNASSIGNED are provisional venue classifications.
# They are not verified provider or execution venue mappings.
# ------------------------------------------------------------

INITIAL_ASSETS = {
    "XAUUSD": (
        "METAL", "Gold / US Dollar",
        "OTC", "XAU", "USD", 3, 4,
    ),
    "XAGUSD": (
        "METAL", "Silver / US Dollar",
        "OTC", "XAG", "USD", 3, 4,
    ),
    "EURUSD": (
        "FOREX", "Euro / US Dollar",
        "OTC", "EUR", "USD", 5, 4,
    ),
    "GBPUSD": (
        "FOREX", "British Pound / US Dollar",
        "OTC", "GBP", "USD", 5, 4,
    ),
    "USDJPY": (
        "FOREX", "US Dollar / Japanese Yen",
        "OTC", "USD", "JPY", 3, 4,
    ),
    "BTCUSD": (
        "CRYPTO", "Bitcoin / US Dollar",
        "UNASSIGNED", "BTC", "USD", 2, 8,
    ),
    "ETHUSD": (
        "CRYPTO", "Ethereum / US Dollar",
        "UNASSIGNED", "ETH", "USD", 2, 8,
    ),
    "SPY": (
        "ETF", "SPDR S&P 500 ETF Trust",
        "NYSE_ARCA", None, "USD", 2, 6,
    ),
    "QQQ": (
        "ETF", "Invesco QQQ Trust",
        "NASDAQ", None, "USD", 2, 6,
    ),
}


def seed_assets() -> None:
    """Register initial categories and configured assets."""

    print("===== 1. VERIFY TRADING SAFETY =====")

    settings = get_settings()

    if settings.auto_trade_enabled:
        raise RuntimeError("Automatic trading must be disabled.")

    if settings.live_trading_enabled:
        raise RuntimeError("Real-money trading must be disabled.")

    print("PASS: Automatic trading disabled.")
    print("PASS: Real-money trading disabled.")

    print("\n===== 2. VERIFY DATABASE CONFIGURATION =====")

    database_url = get_database_url()

    if database_url.get_backend_name() != "sqlite":
        raise RuntimeError("Only SQLite is currently supported.")

    if database_url.database in (None, "", ":memory:"):
        raise RuntimeError("Persistent database required.")

    database_path = Path(database_url.database).resolve()

    if not database_path.is_file():
        raise RuntimeError(
            "Database does not exist. "
            "Run scripts/initialize_database.py first."
        )

    print(f"Database: {database_path}")

    configured_assets = list(settings.supported_assets)

    if len(configured_assets) != len(set(configured_assets)):
        raise RuntimeError("Duplicate configured assets.")

    unknown_assets = set(configured_assets) - set(INITIAL_ASSETS)

    if unknown_assets:
        raise RuntimeError(
            f"Missing asset definitions: {sorted(unknown_assets)}"
        )

    engine = create_database_engine(database_url)

    try:

        print("\n===== 3. VERIFY MIGRATION REVISION =====")

        migration_config = Config(
            str(PROJECT_ROOT / "alembic.ini")
        )

        expected_heads = tuple(
            ScriptDirectory.from_config(
                migration_config
            ).get_heads()
        )

        with engine.connect() as connection:

            current_heads = MigrationContext.configure(
                connection
            ).get_current_heads()

            if current_heads != expected_heads:
                raise RuntimeError(
                    "Database migration revision mismatch."
                )

        print("PASS: Database migration verified.")

        categories_created = 0
        categories_existing = 0
        assets_created = 0
        assets_existing = 0

        # One transaction protects against partial registration.

        with Session(engine) as session:

            with session.begin():

                print("\n===== 4. REGISTER ASSET CATEGORIES =====")

                categories = {}

                for code, name in INITIAL_CATEGORIES.items():

                    category = session.scalar(
                        select(AssetCategory).where(
                            AssetCategory.code == code
                        )
                    )

                    if category is None:

                        category = AssetCategory(
                            code=code,
                            name=name,
                            is_active=True,
                        )

                        session.add(category)
                        session.flush()

                        categories_created += 1

                        print(f"CREATED: {code:<12} {name}")

                    else:

                        categories_existing += 1

                        print(f"EXISTS:  {code:<12} {name}")

                    categories[code] = category

                print("\n===== 5. REGISTER TRADING ASSETS =====")

                for symbol in configured_assets:

                    (
                        category_code,
                        name,
                        exchange,
                        base_currency,
                        quote_currency,
                        price_precision,
                        quantity_precision,
                    ) = INITIAL_ASSETS[symbol]

                    asset = session.scalar(
                        select(Asset).where(
                            Asset.symbol == symbol,
                            Asset.exchange == exchange,
                        )
                    )

                    if asset is None:

                        asset = Asset(
                            category_id=categories[
                                category_code
                            ].id,
                            symbol=symbol,
                            name=name,
                            exchange=exchange,
                            base_currency=base_currency,
                            quote_currency=quote_currency,
                            price_precision=price_precision,
                            quantity_precision=quantity_precision,
                            is_active=True,
                        )

                        session.add(asset)

                        assets_created += 1

                        print(
                            f"CREATED: {symbol:<10} "
                            f"{category_code:<8} {name}"
                        )

                    else:

                        assets_existing += 1

                        print(f"EXISTS:  {symbol}")

        print("\n===== 6. REGISTRATION SUMMARY =====")

        print(f"Categories created:  {categories_created}")
        print(f"Categories existing: {categories_existing}")
        print(f"Assets created:      {assets_created}")
        print(f"Assets existing:     {assets_existing}")

        print("PASS: Registration transaction committed.")

    finally:

        engine.dispose()

    print("\n===== FINAL VERIFICATION =====")

    print("PASS: Asset registration completed.")
    print("PASS: Existing records preserved.")
    print("PASS: Database engine disposed.")


if __name__ == "__main__":

    try:

        seed_assets()

    except Exception as error:

        print(
            f"FAIL: Asset registration: {error}",
            file=sys.stderr,
        )

        sys.exit(1)
