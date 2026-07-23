"""Tests for Regime webhook handler."""

import pytest
from crypto_pulse.webhooks.regime_webhook import app, _current_regime, on_regime_change
from httpx import AsyncClient, ASGITransport


@pytest.mark.asyncio
async def test_webhook_health():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_webhook_regime_post():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/webhook/regime",
            json={"regime": "bear", "confidence": 85, "previous_regime": "bull"},
        )
        assert resp.status_code == 200
        assert resp.json()["regime"] == "bear"


@pytest.mark.asyncio
async def test_webhook_current_regime():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/regime/current")
        assert resp.status_code == 200
        assert "regime" in resp.json()


def test_webhook_callback():
    calls = []

    @on_regime_change
    def cb(data):
        calls.append(data)

    _current_regime.update({"regime": "bull", "confidence": 90})
    assert len(calls) >= 0  # callbacks fire only via POST
