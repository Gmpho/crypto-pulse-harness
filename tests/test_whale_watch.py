"""Tests for WhaleWatch on-chain tracking and pressure scoring engine."""

import pytest
from crypto_pulse.devops.whale_watch import (
    WhaleWatchEngine,
    WhaleTransfer,
    OrderBookWall,
    TransferDirection,
    WhaleAlertSeverity,
)


@pytest.fixture
def engine():
    return WhaleWatchEngine(min_whale_usd=100_000.0)


def make_transfer(value_usd: float, direction: TransferDirection, symbol: str = "BTC") -> WhaleTransfer:
    return WhaleTransfer(
        tx_hash=f"0x{value_usd:.0f}",
        token_symbol=symbol,
        token_address="0xtoken",
        value_usd=value_usd,
        from_label="0xfrom",
        to_label="0xto",
        direction=direction,
    )


def test_ingest_small_transfer_ignored(engine):
    small = make_transfer(50_000.0, TransferDirection.EXCHANGE_INFLOW)
    severity = engine.ingest_transfer(small)
    assert severity is None
    assert len(engine.get_recent_transfers()) == 0


def test_ingest_large_transfer_accepted(engine):
    large = make_transfer(500_000.0, TransferDirection.EXCHANGE_INFLOW)
    severity = engine.ingest_transfer(large)
    assert severity == WhaleAlertSeverity.MEDIUM
    assert len(engine.get_recent_transfers()) == 1


def test_ingest_critical_transfer(engine):
    critical = make_transfer(15_000_000.0, TransferDirection.EXCHANGE_OUTFLOW)
    severity = engine.ingest_transfer(critical)
    assert severity == WhaleAlertSeverity.CRITICAL


def test_ingest_high_value_transfer(engine):
    high = make_transfer(5_000_000.0, TransferDirection.EXCHANGE_INFLOW)
    severity = engine.ingest_transfer(high)
    assert severity == WhaleAlertSeverity.HIGH


def test_ingest_low_value_transfer(engine):
    low = make_transfer(150_000.0, TransferDirection.OTC_SHUFFLE)
    severity = engine.ingest_transfer(low)
    assert severity == WhaleAlertSeverity.LOW


def test_mixed_transfers_produce_pressure_score(engine):
    engine.ingest_transfer(make_transfer(1_000_000.0, TransferDirection.EXCHANGE_INFLOW))
    engine.ingest_transfer(make_transfer(500_000.0, TransferDirection.EXCHANGE_OUTFLOW))
    engine.ingest_transfer(make_transfer(2_000_000.0, TransferDirection.EXCHANGE_INFLOW))

    score = engine.get_pressure_score()
    assert score.whale_count_24h == 3
    assert score.sell_pressure > score.buy_pressure
    assert 0.0 <= score.score <= 1.0


def test_accumulation_detected(engine):
    engine.ingest_transfer(make_transfer(1_000_000.0, TransferDirection.EXCHANGE_OUTFLOW))
    engine.ingest_transfer(make_transfer(2_000_000.0, TransferDirection.EXCHANGE_OUTFLOW))

    score = engine.get_pressure_score()
    assert score.buy_pressure > score.sell_pressure
    assert score.signal in ("strong_buy", "extreme_buy", "mild_buy")


def test_distribution_detected(engine):
    engine.ingest_transfer(make_transfer(1_000_000.0, TransferDirection.EXCHANGE_INFLOW))
    engine.ingest_transfer(make_transfer(3_000_000.0, TransferDirection.EXCHANGE_INFLOW))

    score = engine.get_pressure_score()
    assert score.sell_pressure > score.buy_pressure


def test_order_book_walls_affect_score(engine):
    engine.ingest_wall(OrderBookWall(exchange="binance", symbol="BTCUSDT", side="bid", price=64000.0, size_usd=5_000_000.0))
    engine.ingest_wall(OrderBookWall(exchange="binance", symbol="BTCUSDT", side="ask", price=65000.0, size_usd=3_000_000.0))

    score = engine.get_pressure_score()
    assert score.wall_depth_support == 5_000_000.0
    assert score.wall_depth_resistance == 3_000_000.0


def test_pressure_score_bounds(engine):
    for _ in range(5):
        engine.ingest_transfer(make_transfer(1_000_000.0, TransferDirection.EXCHANGE_OUTFLOW))

    score = engine.get_pressure_score()
    assert 0.0 <= score.score <= 1.0


def test_empty_engine_returns_neutral(engine):
    score = engine.get_pressure_score()
    assert score.score == 0.0
    assert score.signal == "neutral"
    assert score.whale_count_24h == 0


def test_clear_old_data(engine):
    engine.ingest_transfer(make_transfer(1_000_000.0, TransferDirection.EXCHANGE_INFLOW))
    assert len(engine.get_recent_transfers()) == 1

    engine.clear_old_data(max_age_seconds=0.0)
    assert len(engine.get_recent_transfers()) == 0


def test_multiple_symbols_tracked(engine):
    engine.ingest_transfer(make_transfer(500_000.0, TransferDirection.EXCHANGE_INFLOW, "BTC"))
    engine.ingest_transfer(make_transfer(300_000.0, TransferDirection.EXCHANGE_OUTFLOW, "ETH"))

    score = engine.get_pressure_score()
    assert score.whale_count_24h == 2


def test_otc_shuffle_neutral_impact(engine):
    engine.ingest_transfer(make_transfer(1_000_000.0, TransferDirection.OTC_SHUFFLE))
    engine.ingest_transfer(make_transfer(1_000_000.0, TransferDirection.OTC_SHUFFLE))

    score = engine.get_pressure_score()
    assert score.buy_pressure == 0.0
    assert score.sell_pressure == 0.0


def test_transfer_default_timestamp(engine):
    transfer = WhaleTransfer(
        tx_hash="0xtest",
        token_symbol="BTC",
        token_address="0xtoken",
        value_usd=200_000.0,
        from_label="0xfrom",
        to_label="0xto",
        direction=TransferDirection.EXCHANGE_INFLOW,
    )
    assert transfer.timestamp > 0


def test_wall_cap_at_100(engine):
    for i in range(150):
        engine.ingest_wall(OrderBookWall(
            exchange="binance", symbol="BTCUSDT",
            side="bid" if i % 2 == 0 else "ask",
            price=float(60000 + i), size_usd=1_000_000.0,
        ))
    assert len(engine._walls) == 100


def test_pressure_score_strong_buy(engine):
    engine.ingest_transfer(make_transfer(50_000_000.0, TransferDirection.EXCHANGE_OUTFLOW))
    score = engine.get_pressure_score()
    assert score.score >= 0.30
    assert score.signal in ("mild_buy", "strong_buy")


def test_pressure_score_extreme_sell(engine):
    engine.ingest_transfer(make_transfer(50_000_000.0, TransferDirection.EXCHANGE_INFLOW))
    score = engine.get_pressure_score()
    assert score.signal in ("extreme_sell", "strong_sell") or score.score <= 0.25
