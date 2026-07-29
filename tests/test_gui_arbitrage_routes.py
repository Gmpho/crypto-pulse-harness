import os
import pytest
from fastapi.testclient import TestClient
from crypto_pulse.api.server import app

client = TestClient(app)


def test_gui_arbitrage_connect():
    payload = {
        "exchange": "test_exchange",
        "api_key": "test_public_key_123",
        "secret_key": "test_secret_key_456"
    }
    response = client.post("/api/v1/market/arbitrage/connect", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "SUCCESS"
    assert "test_exchange" in data["message"].lower()

    # Clean up test file
    test_file = os.path.join(os.getcwd(), "hummingbot_files", "hummingbot_conf", "connectors", "test_exchange_api_keys.yml")
    if os.path.exists(test_file):
        os.remove(test_file)


def test_gui_arbitrage_control_start():
    payload = {"action": "start", "strategy_name": "SmallBudgetTriangularArb"}
    response = client.post("/api/v1/market/arbitrage/control", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "SUCCESS"
    assert data["action"] == "start"


def test_gui_arbitrage_control_invalid():
    payload = {"action": "invalid_action"}
    response = client.post("/api/v1/market/arbitrage/control", json=payload)
    assert response.status_code == 400


def test_gui_arbitrage_history_summary():
    response = client.get("/api/v1/market/arbitrage/history-summary")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "total_executed_loops" in data
    assert "accumulated_net_gains_usd" in data
