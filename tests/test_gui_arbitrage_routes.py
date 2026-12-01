import os
import pytest
from fastapi.testclient import TestClient
from crypto_pulse.api.server import app
from crypto_pulse.config.settings import settings
from crypto_pulse.db.rls import issue_user_token

client = TestClient(app)
AUTH_HEADERS = {"X-API-Key": settings.api_secret_key} if settings.api_secret_key else {"X-API-Key": "test"}
# Per-user routes resolve identity from a signed token; the shared key alone is
# not an identity.
USER_HEADERS = {**AUTH_HEADERS, "X-User-Token": issue_user_token(settings.app_user_id)}


def _user_connector_dir() -> str:
    return os.path.join(
        os.getcwd(), "hummingbot_files", "hummingbot_conf", "connectors", "users",
        settings.app_user_id,
    )


def test_gui_arbitrage_connect():
    payload = {
        "exchange": "hyperliquid",
        "api_key": "test_public_key_123",
        "secret_key": "test_secret_key_456"
    }
    response = client.post("/api/v1/market/arbitrage/connect", json=payload, headers=USER_HEADERS)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "SUCCESS"
    assert "hyperliquid" in data["message"].lower()

    # Clean up test file from the per-user store and the runtime sync copy.
    for directory in (
        _user_connector_dir(),
        os.path.join(os.getcwd(), "hummingbot_files", "hummingbot_conf", "connectors"),
    ):
        test_file = os.path.join(directory, "hyperliquid_api_keys.yml")
        if os.path.exists(test_file):
            os.remove(test_file)


def test_gui_arbitrage_control_start():
    payload = {"action": "start", "strategy_name": "SmallBudgetTriangularArb"}
    response = client.post("/api/v1/market/arbitrage/control", json=payload, headers=USER_HEADERS)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] in ("SUCCESS", "DEGRADED")
    assert data["action"] == "start"


def test_gui_arbitrage_control_invalid():
    payload = {"action": "invalid_action"}
    response = client.post("/api/v1/market/arbitrage/control", json=payload, headers=USER_HEADERS)
    assert response.status_code == 400


def test_gui_arbitrage_history_summary():
    response = client.get("/api/v1/market/arbitrage/history-summary", headers=USER_HEADERS)
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "total_executed_loops" in data
    assert "accumulated_net_gains_usd" in data
