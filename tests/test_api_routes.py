"""Tests for FastAPI REST layer routes."""

import pytest
from httpx import AsyncClient, ASGITransport
from crypto_pulse.api.server import app


@pytest.mark.asyncio
async def test_health():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["service"] == "crypto-pulse-api"


@pytest.mark.asyncio
async def test_get_regime():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/regime")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] in ("SUCCESS", "SUCCESS_SIMULATED")
        assert "regime" in data


@pytest.mark.asyncio
async def test_get_market_prices():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/market/prices?coins=bitcoin")
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] >= 1
        assert "bitcoin" in data["coins"]


@pytest.mark.asyncio
async def test_get_coin_snapshot():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/market/snapshot/bitcoin")
        assert resp.status_code == 200
        data = resp.json()
        assert data["coin_id"] == "bitcoin"
        assert data["price_usd"] > 0


@pytest.mark.asyncio
async def test_get_open_interest():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/market/open-interest?symbol=BTC")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] in ("SUCCESS", "SUCCESS_SIMULATED")


@pytest.mark.asyncio
async def test_get_funding_rates():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/market/funding-rates?symbol=BTC")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] in ("SUCCESS", "SUCCESS_SIMULATED")


@pytest.mark.asyncio
async def test_crowd_positioning():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/regime/crowd-positioning")
        assert resp.status_code == 200


@pytest.mark.asyncio
async def test_list_strategies():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/backtest/strategies")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["strategies"]) >= 1


@pytest.mark.asyncio
async def test_run_backtest():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/backtest/run",
            json={"strategy_id": "ma_crossover", "initial_capital": 10000, "days": 7, "base_price": 94250, "data_source": "synthetic"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["initial_capital_usd"] == 10000
        assert "total_return_pct" in data
        assert "sharpe_ratio" in data
        assert "max_drawdown_pct" in data


@pytest.mark.asyncio
async def test_executions():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/executions")
        assert resp.status_code == 200
        data = resp.json()
        assert "executions" in data


@pytest.mark.asyncio
async def test_execution_latest():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/executions/latest")
        assert resp.status_code == 200


@pytest.mark.asyncio
async def test_execution_status():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/executions/status")
        assert resp.status_code == 200
        data = resp.json()
        assert "total_events" in data


@pytest.mark.asyncio
async def test_bot_status():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/bot/status")
        assert resp.status_code == 200
        data = resp.json()
        assert "mode" in data
        assert "default_symbol" in data


@pytest.mark.asyncio
async def test_bot_config():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/bot/config")
        assert resp.status_code == 200
        data = resp.json()
        assert data["mode"] in ("paper", "live", "backtest")
        assert data["default_symbol"] == "BTCUSDT"


@pytest.mark.asyncio
async def test_get_memory():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/memory")
        assert resp.status_code == 200
        data = resp.json()
        assert "memory" in data


@pytest.mark.asyncio
async def test_get_heuristics():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/memory/heuristics")
        assert resp.status_code == 200
        data = resp.json()
        assert "heuristics" in data
        assert "count" in data


@pytest.mark.asyncio
async def test_chat_assistant():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/chat",
            json={"message": "What is the current market regime?", "symbol": "BTCUSDT"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "reply" in data
        assert "provider" in data
        assert "model_used" in data

