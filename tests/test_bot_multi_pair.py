"""Tests for multi-pair scanning and continuous mode."""

import pytest
from crypto_pulse.bot import CryptoPulseBot


@pytest.mark.asyncio
async def test_bot_initialization_with_new_components():
    bot = CryptoPulseBot(mode="paper", symbol="BTCUSDT")
    assert bot.mode == "paper"
    assert bot.symbol == "BTCUSDT"
    assert bot.binance_futures_mcp is not None
    assert bot.regime_mcp is not None
    assert bot.llm_router is not None
    assert bot.x402_client is not None
    assert bot.graph_app is not None


@pytest.mark.asyncio
async def test_bot_single_iteration():
    bot = CryptoPulseBot(mode="paper", symbol="BTCUSDT")
    res = await bot.run_single_iteration()
    assert "execution_receipt" in res
    assert "working_memory" in res


@pytest.mark.asyncio
async def test_bot_continuous_mode():
    bot = CryptoPulseBot(mode="paper", symbol="BTCUSDT")
    results = await bot.run_continuous(iterations=2, interval_seconds=1)
    assert len(results) == 2
    for r in results:
        assert "execution_receipt" in r
