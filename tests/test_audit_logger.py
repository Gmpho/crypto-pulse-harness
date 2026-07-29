"""Tests for ComplianceAuditLogger module."""

import pytest
from crypto_pulse.devops.audit_logger import ComplianceAuditLogger


def test_audit_logger_record_entry(tmp_path):
    logger = ComplianceAuditLogger(log_dir=str(tmp_path))
    entry = logger.record_audit_entry(
        event_type="TRADE_EXECUTION",
        user_id="user_123",
        symbol="BTCUSDT",
        action="BUY",
        details={"quantity": 0.001, "price": 50000.0},
        model_used="llama-3.3-70b-versatile",
        risk_score=0.10,
    )
    assert entry["event_type"] == "TRADE_EXECUTION"
    assert entry["symbol"] == "BTCUSDT"
    assert entry["user_id"] == "user_123"

    report = logger.generate_compliance_report([entry])
    assert "Compliance & Security Audit Report" in report
    assert "user_123" in report


def test_langsmith_tracing_setup(monkeypatch):
    import os
    from crypto_pulse.devops.telemetry import setup_langsmith_tracing

    # Test without key: tracing disabled cleanly
    monkeypatch.delenv("LANGCHAIN_API_KEY", raising=False)
    setup_langsmith_tracing()
    assert os.environ.get("LANGCHAIN_TRACING_V2") == "false"

    # Test with key: tracing enabled
    monkeypatch.setenv("LANGCHAIN_API_KEY", "lsv2_test_key_123")
    setup_langsmith_tracing()
    assert os.environ.get("LANGCHAIN_TRACING_V2") == "true"
    assert os.environ.get("LANGCHAIN_PROJECT") == "crypto-pulse-2026"


