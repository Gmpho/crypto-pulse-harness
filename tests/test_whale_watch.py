"""Tests for WhaleWatch engine — tuning, alerts, and JSONL persistence."""

import os
import tempfile

import pytest

from crypto_pulse.devops.whale_watch import (
    WhaleWatchEngine,
    WhaleTransfer,
    TransferDirection,
)


def _make_transfer(value_usd, direction=TransferDirection.EXCHANGE_INFLOW, symbol="BTC", tx_hash=None):
    return WhaleTransfer(
        tx_hash=tx_hash or f"0x{abs(int(value_usd))}",
        token_symbol=symbol,
        token_address="",
        value_usd=value_usd,
        from_label="Whale",
        to_label="Exchange",
        direction=direction,
        chain="ethereum",
    )


@pytest.fixture
def engine():
    # Isolated persist path per test so tests never touch the real shared file.
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "whale_transfers.jsonl")
        yield WhaleWatchEngine(persist_path=path)


def test_tune_updates_scoring_parameters(engine):
    original = engine.min_whale_usd
    config = engine.tune(min_whale_usd=50_000.0)
    assert engine.min_whale_usd == 50_000.0
    assert config["min_whale_usd"] == 50_000.0
    # Untouched params keep their defaults.
    assert config["exchange_inflow_weight"] == engine.exchange_inflow_weight
    assert original != 50_000.0


def test_alerts_only_return_high_severity(engine):
    engine.ingest_transfer(_make_transfer(1_500_000))   # HIGH
    engine.ingest_transfer(_make_transfer(250_000))     # LOW
    alerts = engine.get_alerts(limit=10)
    assert len(alerts) == 1
    assert alerts[0][1].value == "high"
    assert alerts[0][0].value_usd == 1_500_000


def test_persistence_round_trip():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "whale_transfers.jsonl")
        engine = WhaleWatchEngine(persist_path=path)
        engine.ingest_transfer(_make_transfer(100_000, symbol="ETH", tx_hash="0x1"))
        engine.ingest_transfer(_make_transfer(50_000, symbol="SOL", tx_hash="0x2"))

        # A fresh engine pointed at the same file reloads the persisted transfers.
        reloaded = WhaleWatchEngine(persist_path=path)
        transfers = reloaded.get_recent_transfers(limit=10)
        assert len(transfers) == 2
        symbols = {t.token_symbol for t in transfers}
        assert symbols == {"ETH", "SOL"}


def test_below_minimum_not_ingested(engine):
    sev = engine.ingest_transfer(_make_transfer(10_000))
    assert sev is None
    assert len(engine.get_recent_transfers(limit=10)) == 0
