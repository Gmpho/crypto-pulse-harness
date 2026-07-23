"""Tests for GuardrailsManager module."""

import pytest
from crypto_pulse.devops.guardrails import GuardrailsManager, GuardrailRules


def test_guardrails_pass():
    manager = GuardrailsManager()
    passed, reason = manager.evaluate_order(
        symbol="BTCUSDT",
        side="BUY",
        trade_value_usd=50.0,
        slippage_pct=0.002,
        market_regime="bull",
    )
    assert passed is True
    assert reason == "PASSED_USER_GUARDRAILS"


def test_guardrails_exceed_max_size():
    manager = GuardrailsManager()
    passed, reason = manager.evaluate_order(
        symbol="BTCUSDT",
        side="BUY",
        trade_value_usd=500.0,  # Exceeds max $200
        slippage_pct=0.002,
        market_regime="bull",
    )
    assert passed is False
    assert "GUARDRAIL_VIOLATION" in reason


def test_guardrails_bear_regime():
    manager = GuardrailsManager()
    passed, reason = manager.evaluate_order(
        symbol="BTCUSDT",
        side="BUY",
        trade_value_usd=50.0,
        slippage_pct=0.002,
        market_regime="bear",  # Bear regime
    )
    assert passed is False
    assert "entries paused" in reason
