"""Unit tests for Context Engineering Compactor."""

import pytest
from crypto_pulse.context.compactor import compact_market_payload, compact_history


def test_compact_market_payload():
    raw_data = {
        "id": "bitcoin",
        "price_usd": 94250.0,
        "24h_volume": 48000000000.0,
        "trend": "BULLISH",
        "rsi": 65.2,
        "macd_signal": "CROSSOVER",
    }
    result = compact_market_payload(raw_data)
    assert "BITCOIN" in result
    assert "$94,250.00" in result
    assert "BULLISH" in result
    assert "65.2" in result


def test_compact_history():
    memory = [
        {"step": 1, "node": "AlphaScout", "observation": "Obs 1"},
        {"step": 2, "node": "RiskExecutive", "observation": "Obs 2"},
        {"step": 3, "node": "AlphaScout", "observation": "Obs 3"},
    ]
    result = compact_history(memory, max_recent=2)
    assert "Step 2" in result
    assert "Step 3" in result
    assert "Step 1" not in result
