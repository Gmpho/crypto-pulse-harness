"""Tests for CoinGlass MCP Server."""

import pytest
from crypto_pulse.mcp.coinglass_server import CoinGlassMCPServer


@pytest.mark.asyncio
async def test_coinglass_funding_rates():
    server = CoinGlassMCPServer()
    res = await server.fetch_funding_rates("BTC")
    assert res["status"] in ("SUCCESS", "SUCCESS_SIMULATED")
    assert res["symbol"] == "BTC"


@pytest.mark.asyncio
async def test_coinglass_open_interest():
    server = CoinGlassMCPServer()
    res = await server.fetch_open_interest("BTC")
    assert res["status"] in ("SUCCESS", "SUCCESS_SIMULATED")
    assert "open_interest_usd" in res or "open_interest" in res


@pytest.mark.asyncio
async def test_coinglass_liquidation_data():
    server = CoinGlassMCPServer()
    res = await server.fetch_liquidation_data("BTC")
    assert res["status"] in ("SUCCESS", "SUCCESS_SIMULATED")
    assert "total_liquidations_24h_usd" in res or "liquidations" in res
