"""Tests for Binance Futures MCP Server (Free Derivatives Intelligence)."""

import pytest
from crypto_pulse.mcp.binance_futures_server import BinanceFuturesMCPServer


@pytest.mark.asyncio
async def test_binance_futures_funding_rates():
    server = BinanceFuturesMCPServer()
    res = await server.fetch_funding_rates("BTC")
    assert res["status"] in ("SUCCESS", "SUCCESS_SIMULATED")
    assert res["symbol"] == "BTC"


@pytest.mark.asyncio
async def test_binance_futures_open_interest():
    server = BinanceFuturesMCPServer()
    res = await server.fetch_open_interest("BTC")
    assert res["status"] in ("SUCCESS", "SUCCESS_SIMULATED")
    assert "open_interest_usd" in res


@pytest.mark.asyncio
async def test_binance_futures_liquidation_data():
    server = BinanceFuturesMCPServer()
    res = await server.fetch_liquidation_data("BTC")
    assert res["status"] in ("SUCCESS", "SUCCESS_SIMULATED")
    assert "total_liquidations_24h_usd" in res
