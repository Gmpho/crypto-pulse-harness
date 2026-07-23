"""Unit tests for MCP Server modules."""

import pytest
from crypto_pulse.mcp.coingecko_server import CoinGeckoMCPServer
from crypto_pulse.mcp.binance_server import BinanceMCPServer


@pytest.mark.asyncio
async def test_coingecko_mcp_snapshot():
    cg_server = CoinGeckoMCPServer()
    res = await cg_server.fetch_market_snapshot("bitcoin")
    assert res["status"] in ["SUCCESS", "SUCCESS_SIMULATED"]
    assert res["coin_id"] == "bitcoin"
    assert res["price_usd"] > 0


@pytest.mark.asyncio
async def test_binance_mcp_paper_execution():
    binance_server = BinanceMCPServer(mode="paper")
    receipt = await binance_server.execute_trade_order(
        symbol="BTCUSDT", side="BUY", quantity=0.002, target_price=94250.0
    )
    assert receipt["status"] == "SUCCESS"
    assert receipt["mode"] == "PAPER_TRADING"
    assert "RECEIPT_" in receipt["receipt_hash"]


@pytest.mark.asyncio
async def test_geckoterminal_new_pools():
    cg_server = CoinGeckoMCPServer()
    res = await cg_server.fetch_geckoterminal_new_pools("solana")
    assert res["status"] in ["SUCCESS", "SUCCESS_SIMULATED"]
    assert res["network"] == "solana"
    assert res["pool_count"] >= 1

