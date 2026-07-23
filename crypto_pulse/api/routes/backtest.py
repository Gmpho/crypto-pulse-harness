"""Backtesting endpoints."""

import logging
from typing import Optional
from fastapi import APIRouter, HTTPException, Body
from crypto_pulse.backtest.engine import BacktestEngine
from crypto_pulse.strategies.base import BaseStrategy

logger = logging.getLogger(__name__)
router = APIRouter(tags=["backtest"])


class MaCrossoverStrategy(BaseStrategy):
    """Simple moving average crossover strategy for backtesting."""
    def __init__(self, fast_period: int = 7, slow_period: int = 25):
        super().__init__(name=f"MA_Crossover_{fast_period}_{slow_period}")
        self.fast_period = fast_period
        self.slow_period = slow_period

    def evaluate(self, df):
        import pandas as pd
        close = df["close"]
        fast_ma = close.rolling(self.fast_period).mean()
        slow_ma = close.rolling(self.slow_period).mean()
        if len(close) < 2:
            return "HOLD", 0.0, {"reason": "insufficient_data"}
        if fast_ma.iloc[-1] > slow_ma.iloc[-1] and fast_ma.iloc[-2] <= slow_ma.iloc[-2]:
            return "BUY", 0.65, {"strategy": self.name, "fast_ma": float(fast_ma.iloc[-1]),
                                 "slow_ma": float(slow_ma.iloc[-1])}
        if fast_ma.iloc[-1] < slow_ma.iloc[-1] and fast_ma.iloc[-2] >= slow_ma.iloc[-2]:
            return "SELL", 0.60, {"strategy": self.name, "fast_ma": float(fast_ma.iloc[-1]),
                                  "slow_ma": float(slow_ma.iloc[-1])}
        return "HOLD", 0.0, {"reason": "no_crossover"}


STRATEGIES = {
    "ma_crossover": lambda: MaCrossoverStrategy(),
}


@router.get("/backtest/strategies")
async def list_strategies():
    return {
        "strategies": [
            {"id": "ma_crossover", "name": "MA Crossover (7/25)", "description": "Moving average crossover strategy"},
        ]
    }


@router.post("/backtest/run")
async def run_backtest(
    strategy_id: str = Body(default="ma_crossover"),
    initial_capital: float = Body(default=10000.0, ge=100),
    days: int = Body(default=30, ge=7, le=365),
    base_price: float = Body(default=94250.0, ge=1000),
):
    if strategy_id not in STRATEGIES:
        raise HTTPException(status_code=400, detail=f"Unknown strategy: {strategy_id}")
    strategy = STRATEGIES[strategy_id]()
    engine = BacktestEngine(initial_capital_usd=initial_capital)
    df = engine.generate_synthetic_ohlcv(days=days, base_price=base_price)
    try:
        return engine.run_backtest(strategy, df)
    except Exception as e:
        logger.error(f"Backtest failed: {e}")
        raise HTTPException(status_code=500, detail="Backtest execution failed")
