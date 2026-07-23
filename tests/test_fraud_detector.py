"""Tests for FraudDetector module."""

import pytest
from crypto_pulse.devops.fraud_detector import FraudDetector, AnomalyScanResult


def test_fraud_detector_normal_trade():
    detector = FraudDetector()
    res = detector.scan_trade_proposal(
        symbol="BTCUSDT",
        side="BUY",
        quantity=0.001,
        target_price=50000.0,  # $50 USD
        volume_24h_usd=10_000_000.0,
        recent_price_volatility_pct=0.02,
    )
    assert isinstance(res, AnomalyScanResult)
    assert res.is_safe is True
    assert res.verdict == "APPROVED"
    assert res.risk_score < 0.70


def test_fraud_detector_excessive_volatility():
    detector = FraudDetector()
    res = detector.scan_trade_proposal(
        symbol="BTCUSDT",
        side="BUY",
        quantity=0.001,
        target_price=50000.0,
        volume_24h_usd=10_000_000.0,
        recent_price_volatility_pct=0.25,  # 25% volatility anomaly
    )
    assert res.is_safe is False
    assert res.verdict == "REJECTED_ANOMALY"
    assert "volatility anomaly" in res.rejection_reason
