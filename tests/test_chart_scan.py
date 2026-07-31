"""Tests for the protected POST /api/v1/chat/scan chart-analysis endpoint."""

import pytest
from unittest.mock import MagicMock, AsyncMock

from fastapi.testclient import TestClient

from crypto_pulse.api.server import app
from crypto_pulse.api.routes import chat as chat_routes
from crypto_pulse.llm.router import LLMResponse
from crypto_pulse.config.settings import settings

TEST_KEY = "test-secret-key-123"


@pytest.fixture(autouse=True)
def _isolate_externals(monkeypatch):
    """Keep tests hermetic: no network, no DB, no real LLM calls."""
    monkeypatch.setattr(settings, "api_secret_key", TEST_KEY)

    async def fake_context(question):
        return "FIXED_TEST_CONTEXT\nRegime: BULL\n", ["source1", "source2"]

    monkeypatch.setattr(chat_routes, "_build_scan_context", fake_context)

    vision_resp = LLMResponse(
        content="BUY setup: breakout above resistance with high volume.",
        model_used="qwen/qwen3.6-27b",
        provider="groq",
        latency_ms=1500.0,
    )
    text_resp = LLMResponse(
        content="Uptrend over the window with pullback to support.",
        model_used="llama-3.3-70b-versatile",
        provider="groq",
        latency_ms=800.0,
    )
    monkeypatch.setattr(
        chat_routes.llm_router,
        "generate_vision",
        MagicMock(return_value=vision_resp),
    )
    monkeypatch.setattr(
        chat_routes.llm_router,
        "generate",
        MagicMock(return_value=text_resp),
    )

    class FakeCG:
        def __init__(self, api_key=""):
            pass

        async def fetch_market_history(self, coin_id, days):
            return {
                "coin": coin_id,
                "days": days,
                "prices": [(i * 3600, 100.0 + i) for i in range(10)],
            }

    monkeypatch.setattr(chat_routes, "CoinGeckoMCPServer", FakeCG)


@pytest.fixture()
def client():
    return TestClient(app)


def _headers():
    return {"X-API-Key": TEST_KEY}


def test_scan_requires_api_key_when_set(client):
    resp = client.post("/api/v1/chat/scan", json={"text": "analyze"})
    assert resp.status_code == 422


def test_scan_wrong_api_key_rejected(client):
    resp = client.post(
        "/api/v1/chat/scan",
        json={"text": "analyze"},
        headers={"X-API-Key": "wrong-key"},
    )
    assert resp.status_code == 401


def test_scan_no_input_returns_guidance(client):
    resp = client.post("/api/v1/chat/scan", json={}, headers=_headers())
    assert resp.status_code == 200
    data = resp.json()
    assert "screenshot" in data["reply"].lower()
    assert data["model_used"] == "none"


def test_scan_image_uses_vision_model(client):
    resp = client.post(
        "/api/v1/chat/scan",
        json={
            "text": "Is this bullish?",
            "image_base64": "data:image/png;base64,aGVsbG8=",
            "image_mime": "image/png",
        },
        headers=_headers(),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["reply"] == "BUY setup: breakout above resistance with high volume."
    assert data["model_used"] == "qwen/qwen3.6-27b"
    assert data["provider"] == "groq"
    assert data["web_sources"] == ["source1", "source2"]
    chat_routes.llm_router.generate_vision.assert_called_once()


def test_scan_image_passes_through_mime(client):
    client.post(
        "/api/v1/chat/scan",
        json={"image_base64": "aGVsbG8=", "image_mime": "image/jpeg"},
        headers=_headers(),
    )
    kwargs = chat_routes.llm_router.generate_vision.call_args.kwargs
    assert kwargs["mime"] == "image/jpeg"


def test_scan_live_coin_uses_text_model(client):
    resp = client.post(
        "/api/v1/chat/scan",
        json={"coin": "bitcoin", "days": 7, "text": "trend?"},
        headers=_headers(),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["model_used"] == "llama-3.3-70b-versatile"
    assert "pullback" in data["reply"]
    chat_routes.llm_router.generate.assert_called_once()


def test_scan_live_coin_passes_series_to_prompt(client):
    client.post(
        "/api/v1/chat/scan",
        json={"coin": "ethereum", "days": 30},
        headers=_headers(),
    )
    kwargs = chat_routes.llm_router.generate.call_args.kwargs
    assert "100.000000" in kwargs["system_prompt"]
    assert "ethereum" in kwargs["user_prompt"]


def test_scan_requests_reject_out_of_range_days(client):
    resp = client.post(
        "/api/v1/chat/scan",
        json={"coin": "bitcoin", "days": 999},
        headers=_headers(),
    )
    assert resp.status_code == 422


def test_scan_defaults_days_to_7(client):
    client.post("/api/v1/chat/scan", json={"coin": "bitcoin"}, headers=_headers())
    kwargs = chat_routes.llm_router.generate.call_args.kwargs
    assert "7 days" in kwargs["user_prompt"]


def test_chart_scan_request_validation():
    from crypto_pulse.api.routes.chat import ChartScanRequest

    req = ChartScanRequest()
    assert req.days == 7
    assert req.image_mime == "image/png"
    assert req.text == ""

    req2 = ChartScanRequest(coin="bitcoin", days=14)
    assert req2.coin == "bitcoin"
    assert req2.days == 14
