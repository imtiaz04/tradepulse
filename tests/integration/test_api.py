# ==========================================================
# TradePulse - Backend API Integration Tests
#
# Purpose:
# Verify application endpoints, response contents,
# application health and trading readiness restrictions.
#
# Safety:
# Confirm that automatic execution and premature
# real-money trading remain disabled.
#
# Future:
# These tests will run through GitHub Actions CI/CD.
# ==========================================================

from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import app


# Create an isolated API test client.
# The context manager runs startup and shutdown events.
@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


# Verify application information endpoint.
def test_application_information(client):

    response = client.get("/")

    assert response.status_code == 200

    data = response.json()

    assert data["application"] == "TradePulse"
    assert data["version"] == app.version
    assert data["trading_mode"] == "paper"
    assert data["documentation"] == "/docs"


# Verify application health.
def test_health_endpoint(client):

    response = client.get("/healthz")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "healthy"
    assert data["service"] == "tradepulse-backend"


# Verify that health timestamps use UTC.
def test_health_timestamp(client):

    response = client.get("/healthz")

    timestamp = datetime.fromisoformat(
        response.json()["timestamp"]
    )

    assert timestamp.tzinfo is not None
    assert timestamp.utcoffset() == timedelta(0)


# Verify that incomplete trading functionality
# cannot report itself as ready.
def test_trading_readiness(client):

    response = client.get("/readyz")

    assert response.status_code == 503

    data = response.json()

    assert data["status"] == "not_ready"
    assert data["market_data_connection_verified"] is False
    assert data["strategy_engine_ready"] is False
    assert data["prediction_engine_ready"] is False
    assert data["risk_engine_ready"] is False
    assert data["decision_engine_ready"] is False
    assert data["real_money_trading_ready"] is False


# Verify automatic execution remains disabled.
def test_automatic_trading_disabled(client):

    response = client.get("/")

    assert response.json()[
        "automatic_trading_enabled"
    ] is False


# Verify premature real-money trading remains disabled.
def test_real_money_trading_disabled(client):

    response = client.get("/")

    assert response.json()[
        "real_money_trading_enabled"
    ] is False


# Verify Swagger API documentation.
def test_swagger_documentation(client):

    response = client.get("/docs")

    assert response.status_code == 200
    assert "swagger" in response.text.lower()


# Verify ReDoc API documentation.
def test_redoc_documentation(client):

    response = client.get("/redoc")

    assert response.status_code == 200
    assert "redoc" in response.text.lower()


# Verify the machine-readable API specification.
def test_openapi_specification(client):

    response = client.get("/openapi.json")

    assert response.status_code == 200

    data = response.json()

    assert data["info"]["title"] == "TradePulse"
    assert "/" in data["paths"]
    assert "/healthz" in data["paths"]
    assert "/readyz" in data["paths"]


# Verify that unknown endpoints return HTTP 404.
def test_unknown_endpoint(client):

    response = client.get("/nonexistent-endpoint")

    assert response.status_code == 404


# Verify unsupported HTTP methods are rejected.
def test_unsupported_http_method(client):

    response = client.post("/healthz")

    assert response.status_code == 405
