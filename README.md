# TradePulse

## Intelligent Multi-Asset Trading Alert, Market Intelligence
## and Risk Management Platform

TradePulse is a Python-based trading decision-support platform
designed to analyze financial markets, identify potential trading
opportunities, generate alerts, and support informed manual trading.

## Project Objectives

- Multi-asset market monitoring
- BUY, SELL, HOLD, EXIT and NO TRADE suggestions
- Entry and exit price suggestions
- Stop-loss and take-profit calculations
- Technical and fundamental analysis
- 50 planned trading strategy and pattern modules
- Economic calendar and geopolitical intelligence
- News and market sentiment analysis
- Independent bullish and bearish analysis
- Experimental 20-second price direction predictions
- Early-warning alerts
- Independent signal validation
- Risk management and capital protection
- Telegram notifications
- Historical backtesting
- Paper trading
- Real-money manual trading decision support

## Current Development Status

Application version: **0.2.0**

| Phase | Development milestone | Status |
|-------|-----------------------|--------|
| 1 | Backend infrastructure | Implemented |
| 2 | Database and persistence infrastructure | Implemented |
| 3 | Live market data integration | Next |
| 4-20 | Intelligence, strategies, risk, alerts and deployment | Planned |

### Phase 1 - Backend Infrastructure

- FastAPI backend and configuration validation
- Centralized UTC logging and rotating log files
- Credential masking in application log handlers
- API health and readiness endpoints
- Automated configuration, logging and API tests
- Dependency version locking

### Phase 2 - Database Infrastructure

- Portable SQLite database configuration
- SQLAlchemy engine and session management
- Alembic schema migrations
- Dynamic asset categories and asset registration
- Market tick and OHLC candle storage models
- Exact scaled-integer financial storage
- UTC microsecond timestamp storage
- Automatic transaction commit and rollback
- Database initialization and asset registration scripts
- Database health and readiness monitoring
- POSIX database initialization permission protection
- Automated database and API regression tests

### Database Statistics

| Component | Count |
|-----------|------:|
| Application tables | 4 |
| Application table columns | 52 |
| Check constraints | 56 |
| Database indexes | 9 |
| Initial asset categories | 10 |
| Default registered assets | 9 |

The database foundation is implemented. Live market ingestion,
trading strategies, predictions, risk calculations and trading
alerts are not yet implemented.

See [Database Architecture](docs/DATABASE.md) for technical details
and [Changelog](CHANGELOG.md) for version history.

## Technology Stack

- Python 3.12
- FastAPI
- Uvicorn
- Pydantic
- Pandas
- NumPy
- SQLAlchemy
- SQLite
- Alembic
- HTTPX
- HTTPX2
- WebSockets
- Pytest
- Git

Planned technologies:

- Scikit-learn
- PyTorch
- Docker
- Docker Compose
- GitHub Actions
- Telegram Bot API

## Supported Market Categories

Planned coverage includes:

- Gold and silver
- Forex
- Cryptocurrency
- US stocks and ETFs
- Indian stocks

Market availability will depend on reliable data providers,
licensing restrictions and data quality.

## Project Structure

    tradepulse/
    ├── backend/
    │   ├── app/
    │   │   ├── core/
    │   │   ├── database/
    │   │   └── models/
    │   └── migrations/
    ├── frontend/
    ├── config/
    ├── data/
    ├── logs/
    ├── scripts/
    ├── docs/
    ├── docker/
    ├── tests/
    ├── .github/
    ├── .env.example
    ├── .gitignore
    ├── requirements.txt
    ├── requirements.lock.txt
    ├── alembic.ini
    ├── CHANGELOG.md
    ├── pytest.ini
    └── README.md

## Planned Trading Intelligence

The following capabilities are planned and are not currently
available as operational trading features.

### Technical Analysis

- EMA 3, 4, 9 and 21
- EMA crossovers and trend alignment
- RSI and RSI divergence
- MACD and MACD divergence
- Support and resistance zones
- Fair value gaps (FVG)
- ATR, VWAP and market structure
- Multi-timeframe analysis
- Liquidity zones and false breakout detection

### Market Microstructure

- Order book depth and imbalance
- Bid and ask quantities
- Aggressive buy and sell volume
- Buyer-initiated and seller-initiated trade counts
- Cumulative volume delta
- Large trade and whale activity monitoring
- Liquidation events and estimated liquidation zones
- Open interest and funding rates
- Long and short positioning
- Liquidity sweeps and suspected spoofing indicators

Order book and positioning information is provider-specific.
Trade counts do not represent the number of unique human traders.
Spot gold and forex do not have a single centralized global order book.

### Predictions and Decision Support

- Experimental 20-second directional predictions
- Early warnings separate from validated trading signals
- BUY, SELL, HOLD, EXIT and NO TRADE decisions
- Independent bullish and bearish analysis
- Independent signal validation
- Position sizing and capital protection
- Historical backtesting and paper trading
- Manual real-money trading support after validation

Indicator agreement and technical scores must not be presented
as calibrated probabilities of trading success.

### Planned Presentation

Beginner, Advanced and Professional display modes will use
the same underlying decision and risk engines.

Planned formats include percentages, ratios, progress bars,
actual values, traffic lights, arrows, strength scores,
pie charts, bar charts, line charts, candlestick charts,
gauges, liquidity heatmaps, live order books and plain-language
explanations.

## Local Installation

Prerequisites:

- Python 3.12
- Git
- Internet connection for dependency installation

Clone the public repository:

    git clone https://github.com/imtiaz04/tradepulse.git
    cd tradepulse

Run the remaining commands from the project root.

Create a Python virtual environment:

    python3 -m venv .venv

Activate the environment on Linux or macOS:

    source .venv/bin/activate

On Windows PowerShell:

    .venv\Scripts\Activate.ps1

Install locked dependencies:

    python -m pip install -r requirements.lock.txt

Create a local environment configuration on Linux or macOS:

    if [ ! -f .env ]; then cp .env.example .env; fi
    chmod 600 .env

On Windows PowerShell:

    if (-not (Test-Path .env)) {
        Copy-Item .env.example .env
    }

Never commit the local .env file or real credentials.

## Initialize the Database

After installing dependencies and creating the local environment
configuration, run:

    python scripts/initialize_database.py
    python scripts/seed_assets.py

The initialization script creates the SQLite database, applies
the initial migration and verifies database integrity.

The asset registration script creates the default asset categories
and configured assets without duplicating existing records.

Both scripts can be rerun against a compatible database.

Existing databases with a different migration revision require
inspection and backup before schema upgrades.

The default database location is:

    data/tradepulse.db

On POSIX systems, the initialization command protects the
default data directory with permissions 700 and the database
file with permissions 600.

Database files, local credentials and runtime logs are excluded
from Git.

Windows access-control protection has not yet been verified.

## Start the Backend

    python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8095

## API Endpoints

| Endpoint | Purpose |
|----------|---------|
| / | Application information |
| /healthz | Application process health |
| /healthz/database | Database operational health |
| /readyz | Trading system readiness |
| /docs | Swagger API documentation |
| /redoc | ReDoc API documentation |
| /openapi.json | OpenAPI specification |

The database health endpoint returns HTTP 200 when its
mandatory checks pass and HTTP 503 when they fail.

The application health endpoint is independent of database health.

The readiness endpoint intentionally returns HTTP 503 until
mandatory trading components are implemented and validated.

### Verify the Running Application

Open the following local endpoints in a browser:

- Application: http://127.0.0.1:8095/
- Swagger UI: http://127.0.0.1:8095/docs
- Backend health: http://127.0.0.1:8095/healthz
- Database health: http://127.0.0.1:8095/healthz/database
- Trading readiness: http://127.0.0.1:8095/readyz

Expected results after successful initialization:

| Endpoint | Expected HTTP status |
|----------|---------------------:|
| / | 200 |
| /healthz | 200 |
| /healthz/database | 200 |
| /readyz | 503 |

A healthy database does not mean the trading system is ready.

## Run Automated Tests

    python -m pytest -v

Verify dependency compatibility:

    python -m pip check

The Phase 2 complete automated regression passed all 598 tests
in 102.71 seconds on Ubuntu with Python 3.12.3.

This includes database initialization, permission protection,
migration, financial precision, transaction management,
configuration, logging and API integration tests.

Automated software tests do not establish trading accuracy,
profitability or real-money trading readiness.

## Known Limitations

- Live market data providers are not yet connected.
- Asset exchange identifiers and precision settings are provisional.
- High-frequency database performance is not yet benchmarked.
- Database backup and crash recovery procedures are pending.
- SQLite sidecar permissions during normal operation require verification.
- Database encryption is not implemented.
- PostgreSQL and Windows compatibility are not fully verified.
- Production deployment and CI/CD are planned.
- Reliable zero-cost market coverage is not guaranteed.

## Trading Safety

TradePulse currently operates in development and paper mode.

Automatic trade execution is disabled.
Real-money trading readiness is disabled.

Experimental predictions must remain separate from validated
trading signals.

The system will require market data validation, risk controls,
backtesting and paper trading before real-money use is considered.

## Cost Objective

TradePulse aims to use free and open-source technologies wherever
possible.

Reliable real-time financial market data may require paid services.
Zero-cost real-time coverage across all markets is not guaranteed.

## Disclaimer

TradePulse is an experimental trading decision-support platform.

Trading involves financial risk. No strategy, indicator,
prediction model or software system guarantees profits or
prevents financial losses.

Users remain responsible for their trading decisions.
