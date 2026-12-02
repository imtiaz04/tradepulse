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

Phase 1: Backend Infrastructure

Implemented:

- FastAPI backend
- Environment configuration
- Configuration validation
- Centralized logging
- Credential masking in application log handlers
- Rotating log files
- API health and readiness endpoints
- Automated configuration tests
- Automated logging tests
- API integration tests
- Dependency version locking

Current automated test baseline: 47 passing tests.

Trading strategies, market data integrations, prediction models,
risk calculations and trading alerts are not yet implemented.

## Technology Stack

- Python 3.12
- FastAPI
- Uvicorn
- Pydantic
- Pandas
- NumPy
- SQLAlchemy
- SQLite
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
    │   └── app/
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
    ├── pytest.ini
    └── README.md

## Local Installation

Prerequisites:

- Python 3.12
- Git
- Internet connection for dependency installation

Run the following commands from the project root.

Create a Python virtual environment:

    python3 -m venv .venv

Activate the environment on Linux or macOS:

    source .venv/bin/activate

On Windows PowerShell:

    .venv\Scripts\Activate.ps1

Install locked dependencies:

    python -m pip install -r requirements.lock.txt

Create a local environment configuration on Linux or macOS:

    cp .env.example .env

On Windows PowerShell:

    Copy-Item .env.example .env

Never commit the local .env file or real credentials.

## Start the Backend

    python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8095

## API Endpoints

| Endpoint | Purpose |
|----------|---------|
| / | Application information |
| /healthz | Application health |
| /readyz | Trading system readiness |
| /docs | Swagger API documentation |
| /redoc | ReDoc API documentation |
| /openapi.json | OpenAPI specification |

The readiness endpoint intentionally returns HTTP 503 until
mandatory trading components are implemented and validated.

## Run Automated Tests

    python -m pytest -v

Verify dependency compatibility:

    python -m pip check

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
