# TradePulse Database Architecture

## 1. Overview

TradePulse uses SQLite, SQLAlchemy and Alembic as its initial
database infrastructure.

The database supports future market data ingestion, technical
analysis, predictions, signal validation and trading risk management.

The current implementation does not ingest live market prices.

## 2. Database Components

| File | Responsibility |
|------|----------------|
| database/database_url.py | Portable database URL resolution |
| database/session.py | Database engine and session management |
| database/base.py | SQLAlchemy declarative model foundation |
| database/model_registry.py | Central model registration |
| database/transaction.py | Transaction commit and rollback |
| database/health.py | Operational database health checks |
| core/financial_precision.py | Exact financial value conversion |
| core/time_utils.py | UTC timestamp conversion |
| models/asset_category.py | Dynamic asset categories |
| models/asset.py | Financial instrument registration |
| models/market_tick.py | Market tick storage |
| models/market_candle.py | OHLC candle storage |

Application module paths are relative to backend/app.

## 3. Database Relationships

    asset_categories
           |
           | One-to-many
           v
         assets
           |
           +---------------------+
           |                     |
           v                     v
      market_ticks         market_candles

Each asset belongs to one category.

Each asset can have multiple market ticks and market candles.

Foreign key enforcement is enabled for SQLite connections
created through the application database engine.

Referenced categories and assets cannot be deleted when
dependent records prevent deletion.

## 4. Current Schema

| Table | Columns | Check constraints | Indexes |
|-------|--------:|------------------:|--------:|
| asset_categories | 5 | 4 | 0 |
| assets | 12 | 12 | 2 |
| market_ticks | 14 | 13 | 3 |
| market_candles | 21 | 27 | 4 |
| Total | 52 | 56 | 9 |

The Alembic version tracking table is excluded from these totals.

### Asset Categories

Stores dynamic asset category definitions, descriptions and
activation status.

Initial categories:

- METAL
- FOREX
- CRYPTO
- STOCK
- ETF
- INDEX
- COMMODITY
- FUTURES
- OPTION
- BOND

New categories can be registered without introducing a fixed
database enumeration.

### Assets

Stores financial instrument symbols, category relationships,
exchange identifiers, currencies, precision settings, activation
status and timestamps.

Default registered instruments:

| Symbol | Category | Exchange identifier |
|--------|----------|---------------------|
| XAUUSD | METAL | OTC |
| XAGUSD | METAL | OTC |
| EURUSD | FOREX | OTC |
| GBPUSD | FOREX | OTC |
| USDJPY | FOREX | OTC |
| BTCUSD | CRYPTO | UNASSIGNED |
| ETHUSD | CRYPTO | UNASSIGNED |
| SPY | ETF | NYSE_ARCA |
| QQQ | ETF | NASDAQ |

These are initial instrument definitions, not verified live
provider subscriptions.

Exchange identifiers and precision settings must be validated
during provider integration.

### Market Ticks

Stores provider-specific observations including:

- Asset and provider identifiers
- Optional provider event identifier
- Bid, ask and last prices
- Optional volume
- Price and quantity precision
- Market event timestamp
- Receipt timestamp
- Database creation timestamp

Missing market fields remain unavailable rather than fabricated.

Provider event identifiers support duplicate prevention when
reliable identifiers are available.

### Market Candles

Stores provider-specific OHLC market candles including:

- Open, high, low and close prices
- Fixed-duration timeframe
- Price basis: BID, ASK, MID or LAST
- Optional volume and tick count
- Volume type: TRADE, TICK or UNKNOWN
- Open and end timestamps
- Receipt timestamp
- Open or closed candle status
- Financial precision and record timestamps

Database constraints enforce basic OHLC consistency and
valid interval duration.

Exchange-session-aware daily, weekly and monthly aggregation
requires additional implementation.

## 5. Exact Financial Precision

Financial values are represented using Decimal conversions and
scaled signed 64-bit integers.

Example:

    Decimal price: 4250.123
    Precision: 3
    Stored integer: 4250123

The original decimal value can be reconstructed using its
stored precision.

Binary floating-point values are rejected by the financial
conversion utilities.

Values requiring unsupported rounding or exceeding the
integer storage range are rejected.

The supported precision range is 0 through 18 decimal places,
subject to the signed integer storage limit.

Broker-specific tick sizes, order quantities and rounding rules
require separate validation.

## 6. UTC Timestamp Architecture

Application timestamps use UTC.

Persistent timestamps are stored as integer microseconds
relative to the Unix epoch.

Market event time and receipt time are stored separately.

This supports future data freshness and latency checks.

Naive timestamps without timezone information are rejected
by the timestamp conversion utilities.

Exchange-local timezones may be used for session calculations,
but application output remains UTC.

## 7. Database Initialization

From the repository root, with the virtual environment active:

    python scripts/initialize_database.py
    python scripts/seed_assets.py

Default database:

    data/tradepulse.db

Default configuration:

    DATABASE_URL=sqlite:///./data/tradepulse.db

Relative SQLite database paths are resolved against the
project directory.

The initialization script:

1. Verifies trading safety configuration.
2. Resolves the database path.
3. Applies the initial Alembic migration.
4. Verifies the expected tables and migration revision.
5. Checks schema drift and CHECK constraints.
6. Checks SQLite integrity and foreign key enforcement.
7. Disposes database connections.

The registration script creates missing categories and assets
inside a database transaction.

Existing asset settings are preserved.

Repeated registration does not duplicate existing records.

No sample market prices are inserted into the persistent database.

## 8. Migration Management

Migration configuration:

    alembic.ini

Migration directory:

    backend/migrations/

Initial migration revision:

    4a39520ce658

Inspect migration status:

    python -m alembic current
    python -m alembic heads
    python -m alembic history

Use the initialization script for initial database creation.

Existing databases requiring a different schema revision must
be inspected and backed up before migration.

Do not run downgrade or destructive reset commands against
a database containing valuable trading records.

Migration downgrade and re-upgrade tests use isolated
temporary databases.

## 9. Transaction Management

The database_transaction context manager provides automatic
transaction commit, rollback and session cleanup.

Example:

    from app.database.transaction import database_transaction

    with database_transaction() as session:
        # Perform related database operations here.
        pass

Successful operations are committed together.

Exceptions cause the transaction to roll back.

Network requests and lengthy computations should remain
outside database transactions.

Do not manually commit or roll back inside the managed
transaction block.

## 10. Operational Health

### GET /healthz

Reports application process health.

### GET /healthz/database

Checks:

- Persistent database existence
- Database connectivity
- Required application tables
- Current migration revision
- Foreign key enforcement
- Configured active assets and categories

Returns HTTP 200 when mandatory checks pass.

Returns HTTP 503 when mandatory checks fail.

Internal exception details are not exposed in the response.

The health check reports response time and a UTC timestamp.

It is not a complete database integrity or performance audit.

### GET /readyz

Reports overall trading system readiness.

The endpoint intentionally returns HTTP 503 while mandatory
trading components remain incomplete.

Database health alone cannot enable trading.

## 11. Security and Permissions

The standalone initialization command temporarily applies
a restrictive POSIX umask of 0077.

The original process umask is restored after execution.

Default data directory permissions:

    700

Database file permissions:

    600

Existing custom database directories retain their permissions.

Local environment files, database files, SQLite sidecar files
and runtime logs are excluded from Git.

File permissions are not database encryption.

Windows access-control protection and normal-runtime sidecar
permissions require further verification.

Direct migration commands do not necessarily apply the same
permission protection as the initialization script.

## 12. Automated Tests

Run the complete test suite:

    python -m pytest -q

Run database initialization tests:

    python -m pytest tests/integration/test_database_initialization.py -v

Run migration tests:

    python -m pytest tests/integration/test_database_migrations.py -v

Run database health tests:

    python -m pytest tests/unit/test_database_health.py -v

Run database health API tests:

    python -m pytest tests/integration/test_database_health_api.py -v

Database-specific tests use temporary or in-memory databases.
API health contract tests use simulated health responses.

## 13. Planned Database Expansion

Future development phases will introduce storage for:

- Market data quality events
- Technical indicators and strategy results
- Support and resistance zones
- Fair value gaps
- Order books and market trades
- Order flow metrics
- Whale activity and liquidation events
- Open interest and funding rates
- Market news and economic events
- Geopolitical and sentiment intelligence
- Bullish and bearish analysis
- Predictions and prediction outcomes
- Early warnings and validated signals
- Risk assessments
- Paper trading accounts and positions
- Manual trading history and trading journals
- Alert delivery history
- Backtesting results
- System events and audit records

These models are planned and are not part of the current schema.

## 14. Outstanding Limitations

- Concurrent initialization and high-frequency write performance
- Backup, restore and crash recovery procedures
- SQLite WAL and journal permissions during normal operation
- Database encryption and production access control
- Full PostgreSQL and Windows compatibility
- Provider-specific data validation and duplicate detection
- Candle revision history and lookahead-bias prevention
- Production monitoring and retention policies

Database infrastructure tests do not establish trading
profitability or real-money trading readiness.
