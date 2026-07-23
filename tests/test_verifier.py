"""Unit tests for RiskVerifier deterministic risk gatekeeper."""

import pytest
from crypto_pulse.devops.verifier import RiskVerifier


def test_verifier_capital_downsizing():
    verifier = RiskVerifier(max_allocation_usd=200.0)
    # Proposed trade: 0.005 BTC @ $90,000 = $450 USD (exceeds $200 limit)
    approved, msg, params = verifier.verify_proposal(
        symbol="BTCUSDT",
        side="BUY",
        quantity=0.005,
        target_price=90000.0,
        current_market_price=90000.0,
        available_balance_usd=5000.0,
    )

    assert approved is True
    assert "DOWNSIZING" in msg
    assert params["value_usd"] <= 200.0
    assert params["adjusted_quantity"] < 0.005


def test_verifier_insufficient_balance():
    verifier = RiskVerifier(max_allocation_usd=200.0)
    approved, msg, _ = verifier.verify_proposal(
        symbol="BTCUSDT",
        side="BUY",
        quantity=0.001,
        target_price=100000.0,  # $100 total
        current_market_price=100000.0,
        available_balance_usd=50.0,  # Only $50 available
    )

    assert approved is False
    assert "Insufficient balance" in msg


def test_verifier_excessive_slippage():
    verifier = RiskVerifier(max_allocation_usd=200.0, max_slippage=0.005)
    # Proposed target price $91,000 when market is $90,000 -> ~1.1% slippage
    approved, msg, _ = verifier.verify_proposal(
        symbol="BTCUSDT",
        side="BUY",
        quantity=0.001,
        target_price=91000.0,
        current_market_price=90000.0,
        available_balance_usd=1000.0,
    )

    assert approved is False
    assert "Excessive slippage" in msg
