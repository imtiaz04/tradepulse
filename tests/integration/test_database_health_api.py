# ============================================================
# TradePulse - Database Health API Integration Tests
# ============================================================
#
# Purpose:
# Verify database health HTTP responses and overall trading
# readiness safety gates.
#
# Safety:
# Simulated database health results are injected into the API.
# No test modifies the persistent TradePulse database.
#
# Future integration:
# CI/CD, dashboard monitoring and trading readiness checks.
# ============================================================

from datetime import datetime, timedelta
from importlib import import_module

import pytest

from fastapi.testclient import TestClient


main_module = import_module("app.main")


# ------------------------------------------------------------
# Representative database health response.
# ------------------------------------------------------------

@pytest.fixture
def database_state():

    return {
        "status": "healthy",
        "database_exists": True,
        "connection_verified": True,
        "migration_current": True,
        "required_tables_present": True,
        "foreign_keys_enabled": True,
        "configured_assets_available": True,
        "configured_asset_count": 9,
        "available_asset_count": 9,
        "missing_assets": [],
        "migration_revision": "4a39520ce658",
        "error_code": None,
        "response_time_ms": 5.25,
        "timestamp": "2026-12-02T21:46:07.510804Z",
    }


@pytest.fixture
def client(monkeypatch, database_state):

    # Replace the health service only.
    # FastAPI routing and HTTP response handling remain real.

    monkeypatch.setattr(
        main_module,
        "check_database_health",
        lambda: database_state.copy(),
    )

    with TestClient(main_module.app) as test_client:

        yield test_client


def mark_unhealthy(database_state, error_code, **changes):
    """Simulate a database failure."""

    database_state.update(
        {
            "status": "unhealthy",
            "error_code": error_code,
        }
    )

    database_state.update(changes)


# ------------------------------------------------------------
# Test 1: Healthy database.
# ------------------------------------------------------------

def test_database_health_returns_200(client):

    response = client.get("/healthz/database")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


# ------------------------------------------------------------
# Test 2: Unhealthy database.
# ------------------------------------------------------------

def test_unhealthy_database_returns_503(
    client,
    database_state,
):

    mark_unhealthy(
        database_state,
        "DATABASE_CHECK_FAILED",
        foreign_keys_enabled=False,
    )

    response = client.get("/healthz/database")

    assert response.status_code == 503
    assert response.json()["status"] == "unhealthy"


# ------------------------------------------------------------
# Test 3: Missing database.
# ------------------------------------------------------------

def test_missing_database_returns_503(
    client,
    database_state,
):

    mark_unhealthy(
        database_state,
        "DATABASE_NOT_FOUND",
        database_exists=False,
        connection_verified=False,
        migration_current=False,
        required_tables_present=False,
        foreign_keys_enabled=False,
        configured_assets_available=False,
        available_asset_count=0,
        migration_revision=None,
    )

    response = client.get("/healthz/database")

    assert response.status_code == 503
    assert response.json()["database_exists"] is False

    assert response.json()["error_code"] == (
        "DATABASE_NOT_FOUND"
    )


# ------------------------------------------------------------
# Test 4: Corrupted database.
# ------------------------------------------------------------

def test_corrupted_database_returns_503(
    client,
    database_state,
):

    mark_unhealthy(
        database_state,
        "DATABASE_HEALTH_CHECK_ERROR",
        required_tables_present=False,
        migration_current=False,
        configured_assets_available=False,
        available_asset_count=0,
        migration_revision=None,
    )

    response = client.get("/healthz/database")

    assert response.status_code == 503

    assert response.json()["error_code"] == (
        "DATABASE_HEALTH_CHECK_ERROR"
    )


# ------------------------------------------------------------
# Test 5: Outdated migration.
# ------------------------------------------------------------

def test_outdated_migration_returns_503(
    client,
    database_state,
):

    mark_unhealthy(
        database_state,
        "DATABASE_CHECK_FAILED",
        migration_current=False,
        migration_revision="outdated_revision",
    )

    response = client.get("/healthz/database")

    assert response.status_code == 503
    assert response.json()["migration_current"] is False


# ------------------------------------------------------------
# Test 6: Missing configured assets.
# ------------------------------------------------------------

def test_missing_assets_returns_503(
    client,
    database_state,
):

    mark_unhealthy(
        database_state,
        "DATABASE_CHECK_FAILED",
        configured_assets_available=False,
        available_asset_count=7,
        missing_assets=["BTCUSD", "XAUUSD"],
    )

    response = client.get("/healthz/database")

    assert response.status_code == 503

    assert response.json()["missing_assets"] == [
        "BTCUSD",
        "XAUUSD",
    ]


# ------------------------------------------------------------
# Test 7: Backend process health remains independent.
# ------------------------------------------------------------

def test_backend_health_during_database_failure(
    client,
    database_state,
):

    mark_unhealthy(
        database_state,
        "DATABASE_HEALTH_CHECK_ERROR",
        connection_verified=False,
    )

    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


# ------------------------------------------------------------
# Test 8: Healthy database does not enable trading.
# ------------------------------------------------------------

def test_healthy_database_does_not_enable_trading(
    client,
):

    response = client.get("/readyz")

    assert response.status_code == 503

    result = response.json()

    assert result["status"] == "not_ready"
    assert result["database_ready"] is True
    assert result["real_money_trading_ready"] is False


# ------------------------------------------------------------
# Test 9: Unhealthy database blocks readiness.
# ------------------------------------------------------------

def test_unhealthy_database_blocks_readiness(
    client,
    database_state,
):

    mark_unhealthy(
        database_state,
        "DATABASE_CHECK_FAILED",
        migration_current=False,
    )

    response = client.get("/readyz")

    assert response.status_code == 503

    result = response.json()

    assert result["database_ready"] is False

    assert result["database_health"]["status"] == (
        "unhealthy"
    )

    assert result["real_money_trading_ready"] is False


# ------------------------------------------------------------
# Test 10: Mandatory trading safety gates.
# ------------------------------------------------------------

def test_mandatory_trading_safety_gates(client):

    response = client.get("/readyz")

    assert response.status_code == 503

    result = response.json()

    mandatory_components = [
        "market_data_connection_verified",
        "strategy_engine_ready",
        "prediction_engine_ready",
        "risk_engine_ready",
        "decision_engine_ready",
        "real_money_trading_ready",
    ]

    for component in mandatory_components:

        assert result[component] is False

    application = client.get("/").json()

    assert application["automatic_trading_enabled"] is False
    assert application["real_money_trading_enabled"] is False


# ------------------------------------------------------------
# Test 11: Database response structure.
# ------------------------------------------------------------

def test_database_health_response_structure(
    client,
    database_state,
):

    response = client.get("/healthz/database")

    assert response.status_code == 200
    assert response.json() == database_state

    assert response.headers["content-type"].startswith(
        "application/json"
    )


# ------------------------------------------------------------
# Test 12: UTC timestamp is preserved.
# ------------------------------------------------------------

def test_database_health_timestamp_is_utc(client):

    response = client.get("/healthz/database")

    timestamp = response.json()["timestamp"]

    assert timestamp.endswith("Z")

    parsed = datetime.fromisoformat(timestamp)

    assert parsed.utcoffset() == timedelta(0)


# ------------------------------------------------------------
# Test 13: Response time is preserved.
# ------------------------------------------------------------

def test_database_health_response_time(client):

    response = client.get("/healthz/database")

    response_time = response.json()["response_time_ms"]

    assert isinstance(response_time, (int, float))
    assert response_time >= 0


# ------------------------------------------------------------
# Test 14: OpenAPI endpoint registration.
# ------------------------------------------------------------

def test_database_health_openapi_registration(client):

    response = client.get("/openapi.json")

    assert response.status_code == 200

    paths = response.json()["paths"]

    assert "/healthz/database" in paths
    assert "get" in paths["/healthz/database"]
    assert "/healthz" in paths
    assert "/readyz" in paths


# ------------------------------------------------------------
# Test 15: Unsupported HTTP method.
# ------------------------------------------------------------

def test_database_health_rejects_post(client):

    response = client.post("/healthz/database")

    assert response.status_code == 405


# ------------------------------------------------------------
# Test 16: Health reporting recovers after database recovery.
# ------------------------------------------------------------

def test_database_health_recovers(
    client,
    database_state,
):

    original_state = database_state.copy()

    mark_unhealthy(
        database_state,
        "DATABASE_HEALTH_CHECK_ERROR",
        connection_verified=False,
    )

    failed_response = client.get("/healthz/database")

    assert failed_response.status_code == 503

    # Simulate successful database recovery.

    database_state.clear()
    database_state.update(original_state)

    recovered_response = client.get("/healthz/database")

    assert recovered_response.status_code == 200
    assert recovered_response.json()["status"] == "healthy"

    # Database recovery must not bypass trading safety gates.

    readiness = client.get("/readyz")

    assert readiness.status_code == 503

    assert readiness.json()["database_ready"] is True

    assert readiness.json()[
        "real_money_trading_ready"
    ] is False
