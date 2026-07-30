"""Tests for paper trading sandbox mode — verifies simulated execution paths."""

import pytest
from crypto_pulse.mcp.binance_server import BinanceMCPServer


@pytest.fixture
def server():
    return BinanceMCPServer(mode="paper")


@pytest.mark.asyncio
async def test_sandbox_mode_returns_simulated_fill(server):
    result = await server.execute_trade_order(
        symbol="BTCUSDT",
        side="BUY",
        quantity=0.001,
        target_price=65000.0,
    )
    assert result["mode"] == "PAPER_TRADING"
    assert result["status"] == "SUCCESS"
    assert "order_id" in result
    assert result["symbol"] == "BTCUSDT"
    assert result["side"] == "BUY"
    assert result["quantity"] == 0.001
    assert result["executed_price"] == 65000.0
    assert "total_usd" in result
    assert result["total_usd"] == 65.0


@pytest.mark.asyncio
async def test_sandbox_mode_varied_symbols(server):
    for symbol in ("ETHUSDT", "SOLUSDT", "BNBUSDT"):
        result = await server.execute_trade_order(
            symbol=symbol,
            side="SELL",
            quantity=0.1,
            target_price=2000.0,
        )
        assert result["status"] == "SUCCESS"
        assert result["symbol"] == symbol
        assert result["side"] == "SELL"
        assert result["mode"] == "PAPER_TRADING"


@pytest.mark.asyncio
async def test_sandbox_generates_order_id(server):
    result = await server.execute_trade_order(
        symbol="BTCUSDT", side="BUY", quantity=0.001, target_price=50000.0,
    )
    assert result["order_id"].startswith("SIM_")
    assert len(result["order_id"]) > 4


@pytest.mark.asyncio
async def test_sandbox_triangular_arbitration(server):
    result = await server.execute_triangular_arbitrage_loop(
        triplet=["LTCUSDT", "LTCBTC", "BTCUSDT"],
        allocation_usd=50.0,
        leg_params={"leg1_qty": 0.3, "leg2_qty": 0.3, "leg3_qty": 0.0003},
    )
    assert result["status"] == "SUCCESS"
    assert result["mode"] == "paper"
    assert result["starting_allocation_usd"] == 50.0
    assert len(result.get("leg_receipts", [])) == 3
    assert result["leg_receipts"][0]["leg"] == 1
    assert result["leg_receipts"][2]["leg"] == 3


@pytest.mark.asyncio
async def test_sandbox_market_order(server):
    result = await server.execute_market_order(
        symbol="SOLUSDT", side="BUY", quantity=1.0,
    )
    assert result["status"] == "SUCCESS"
    assert result["mode"] == "PAPER_TRADING"
    assert result["symbol"] == "SOLUSDT"
    assert result["side"] == "BUY"
    assert result["quantity"] == 1.0
