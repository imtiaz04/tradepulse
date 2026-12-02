# ==========================================================
# TradePulse - Main FastAPI Application
#
# Purpose:
# Provide the central backend application for TradePulse.
#
# Responsibilities:
# Initialize application configuration and logging.
# Manage application startup and shutdown.
# Provide application information and health endpoints.
#
# Future:
# Register market data, strategy, intelligence, prediction,
# validation, risk management, trading decision, Telegram,
# backtesting and paper-trading API routers.
#
# Safety:
# No automatic order execution is implemented.
# Real-money trading remains disabled until validated.
# ==========================================================

from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI

from app.core.config import get_settings
from app.core.logging_config import get_logger
from app.database.health import check_database_health
from fastapi.responses import JSONResponse


# Load validated application settings.
settings = get_settings()

# Initialize the application logger.
logger = get_logger("main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application startup and shutdown."""

    logger.info("Starting TradePulse backend.")
    logger.info("Application version: %s", settings.app_version)
    logger.info("Environment: %s", settings.app_env)
    logger.info("Trading mode: %s", settings.trading_mode)

    logger.info(
        "Automatic trading enabled: %s",
        settings.auto_trade_enabled,
    )

    logger.info(
        "Real-money trading enabled: %s",
        settings.live_trading_enabled,
    )

    if settings.market_data_provider == "unconfigured":
        logger.warning("Market data provider is not configured.")

    logger.info("TradePulse backend startup completed.")

    yield

    logger.info("TradePulse backend shutting down.")


# Initialize the central FastAPI application.
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Intelligent Multi-Asset Trading Alert, "
        "Market Intelligence and Risk Management Platform."
    ),
    lifespan=lifespan,
)


# Application information endpoint.
@app.get("/", tags=["Application"])
def application_information():
    """Return basic application information."""

    return {
        "application": settings.app_name,
        "version": settings.app_version,
        "description": (
            "Intelligent Multi-Asset Trading Alert Platform"
        ),
        "environment": settings.app_env,
        "trading_mode": settings.trading_mode,
        "automatic_trading_enabled": settings.auto_trade_enabled,
        "real_money_trading_enabled": settings.live_trading_enabled,
        "documentation": "/docs",
    }


# Basic application liveness endpoint.
@app.get("/healthz", tags=["Monitoring"])
def health_check():
    """Confirm that the backend is running and responding."""

    return {
        "status": "healthy",
        "service": "tradepulse-backend",
        "version": settings.app_version,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# Trading system readiness endpoint.

# ------------------------------------------------------------
# Database operational health.
# HTTP 200: database checks passed.
# HTTP 503: database unavailable or required checks failed.
# ------------------------------------------------------------

@app.get("/healthz/database", tags=["Health"])
def database_health():
    """Return database operational health."""

    result = check_database_health()

    status_code = (
        200
        if result["status"] == "healthy"
        else 503
    )

    return JSONResponse(
        status_code=status_code,
        content=result,
    )


# ------------------------------------------------------------
# Overall trading readiness.
# A healthy database alone must never enable trading.
# ------------------------------------------------------------

@app.get("/readyz", tags=["Health"])
def readiness_check():
    """Return overall TradePulse trading readiness."""

    database_health_result = check_database_health()

    return JSONResponse(
        status_code=503,
        content={
            "status": "not_ready",
            "service": "tradepulse-backend",
            "trading_mode": settings.trading_mode,
            "database_ready": (
                database_health_result["status"] == "healthy"
            ),
            "database_health": database_health_result,
            "market_data_configured": (
                settings.market_data_provider != "unconfigured"
            ),
            "market_data_connection_verified": False,
            "strategy_engine_ready": False,
            "prediction_engine_ready": False,
            "risk_engine_ready": False,
            "decision_engine_ready": False,
            "real_money_trading_ready": False,
            "reason": (
                "Mandatory trading components are not yet "
                "implemented and validated."
            ),
        },
    )
