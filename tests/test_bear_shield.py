"""Tests for Bear Market Shield — automated circuit breaker."""

import pytest
from crypto_pulse.devops.bear_shield import BearMarketShield, RegimeStance


def test_shield_bear_regime_triggers():
    shield = BearMarketShield()
    status = shield.evaluate_regime(RegimeStance.BEARISH, confidence=0.85)
    assert status.active is True
    assert status.stance == RegimeStance.BEARISH
    assert "Regime bearish detected" in status.reason


def test_shield_bullish_regime_no_trigger():
    shield = BearMarketShield()
    status = shield.evaluate_regime(RegimeStance.BULLISH, confidence=0.90)
    assert status.active is False
    assert status.stance == RegimeStance.BULLISH


def test_shield_defensive_regime_triggers():
    shield = BearMarketShield()
    status = shield.evaluate_regime(RegimeStance.DEFENSIVE, confidence=0.75)
    assert status.active is True
    assert status.stance == RegimeStance.DEFENSIVE


def test_shield_low_confidence_no_trigger():
    shield = BearMarketShield()
    status = shield.evaluate_regime(RegimeStance.BEARISH, confidence=0.30)
    assert status.active is False


def test_shield_price_drawdown_triggers():
    shield = BearMarketShield(drawdown_threshold_pct=5.0, max_sequential_drops=2)

    shield.evaluate_price_action(100.0)
    shield.evaluate_price_action(97.0)
    shield.evaluate_price_action(94.0)

    status = shield.evaluate_price_action(90.0)
    assert status.active is True
    assert status.stance == RegimeStance.DEFENSIVE


def test_shield_volatility_spike_triggers():
    shield = BearMarketShield(volatility_spike_threshold_pct=8.0)

    shield.evaluate_price_action(100.0)
    status = shield.evaluate_price_action(91.0)

    assert status.active is True
    assert "volatility" in status.reason


def test_shield_no_trigger_on_stable_prices():
    shield = BearMarketShield(drawdown_threshold_pct=5.0)

    for _ in range(5):
        shield.evaluate_price_action(100.0)

    status = shield.evaluate_price_action(99.5)
    assert status.active is False


def test_shield_strategy_tracking():
    shield = BearMarketShield()
    assert shield.status.halted_strategies == []

    shield.add_strategy("GridTrader")
    shield.add_strategy("FundingRateArb")
    assert len(shield.status.halted_strategies) == 2

    shield.remove_strategy("GridTrader")
    assert len(shield.status.halted_strategies) == 1
    assert "FundingRateArb" in shield.status.halted_strategies


def test_shield_halt_buy_orders_increments_counter():
    shield = BearMarketShield()
    shield.add_strategy("GridTrader")
    assert shield.status.halted_buy_orders == 0
    shield.halt_buy_orders()
    assert shield.status.halted_buy_orders == 1


def test_shield_reset():
    shield = BearMarketShield()
    shield.evaluate_regime(RegimeStance.BEARISH, confidence=0.90)
    shield.add_strategy("GridTrader")
    shield.halt_buy_orders()
    assert shield.status.active is True

    shield.reset()
    assert shield.status.active is False
    assert shield.status.stance == RegimeStance.NEUTRAL
    assert shield.status.halted_strategies == []
    assert shield.status.halted_buy_orders == 0


def test_shield_neutral_regime():
    shield = BearMarketShield()
    status = shield.evaluate_regime(RegimeStance.NEUTRAL, confidence=0.50)
    assert status.active is False
    assert status.stance == RegimeStance.NEUTRAL


def test_shield_chop_regime_no_trigger():
    shield = BearMarketShield()
    status = shield.evaluate_regime(RegimeStance.CHOP, confidence=0.70)
    assert status.active is False
    assert status.stance == RegimeStance.CHOP


def test_shield_price_drawdown_below_threshold():
    shield = BearMarketShield(drawdown_threshold_pct=10.0)
    shield.evaluate_price_action(100.0)
    status = shield.evaluate_price_action(93.0)
    assert status.active is False


def test_shield_volatility_within_threshold():
    shield = BearMarketShield(volatility_spike_threshold_pct=15.0)
    shield.evaluate_price_action(100.0)
    status = shield.evaluate_price_action(92.0)
    assert status.active is False


def test_shield_consecutive_drops_trigger():
    shield = BearMarketShield(drawdown_threshold_pct=2.0, volatility_spike_threshold_pct=50.0, max_sequential_drops=3)
    shield.evaluate_price_action(100.0)
    shield.evaluate_price_action(97.0)
    shield.evaluate_price_action(94.0)
    status = shield.evaluate_price_action(90.0)
    assert status.active is True
    assert "consecutive drops" in status.reason


def test_shield_drawdown_zero_on_first_call():
    shield = BearMarketShield()
    status = shield.evaluate_price_action(100.0)
    assert status.active is False
    assert shield._consecutive_drops == 0
