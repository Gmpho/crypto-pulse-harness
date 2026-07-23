"""Unit tests for strategies and BacktestEngine."""

import pytest
import pandas as pd
from crypto_pulse.strategies.rsi_strategy import RSIStrategy, calculate_rsi
from crypto_pulse.strategies.macd_strategy import MACDStrategy, calculate_macd
from crypto_pulse.strategies.ensemble import EnsembleStrategy
from crypto_pulse.backtest.engine import BacktestEngine


def test_calculate_rsi():
    prices = pd.Series([10, 12, 11, 13, 15, 14, 16, 18, 17, 19, 21, 20, 22, 24, 23, 25])
    rsi = calculate_rsi(prices, period=14)
    assert len(rsi) == len(prices)
    assert 0 <= float(rsi.iloc[-1]) <= 100


def test_rsi_strategy_evaluation():
    strat = RSIStrategy()
    df = pd.DataFrame({"close": [100.0 - i for i in range(20)]})  # Downtrend
    signal, conf, meta = strat.evaluate(df)
    assert signal in ["BUY", "HOLD"]
    assert "rsi" in meta


def test_backtest_engine_run():
    engine = BacktestEngine(initial_capital_usd=5000.0)
    df = engine.generate_synthetic_ohlcv(days=10)
    strat = EnsembleStrategy()
    results = engine.run_backtest(strat, df)

    assert results["initial_capital_usd"] == 5000.0
    assert results["final_portfolio_value_usd"] > 0
    assert "total_return_pct" in results
    assert "sharpe_ratio" in results
