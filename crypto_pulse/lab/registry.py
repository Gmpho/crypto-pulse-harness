"""Strategy registry shared by the Paper Lab and the backtest endpoint."""

from crypto_pulse.strategies.base import BaseStrategy
from crypto_pulse.strategies.macd_strategy import MACDStrategy
from crypto_pulse.strategies.rsi_strategy import RSIStrategy


class MaCrossoverStrategy(BaseStrategy):
    """Simple moving average crossover strategy for backtesting and lab runs."""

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
            return "BUY", 0.65, {
                "strategy": self.name,
                "fast_ma": float(fast_ma.iloc[-1]),
                "slow_ma": float(slow_ma.iloc[-1]),
            }
        if fast_ma.iloc[-1] < slow_ma.iloc[-1] and fast_ma.iloc[-2] >= slow_ma.iloc[-2]:
            return "SELL", 0.60, {
                "strategy": self.name,
                "fast_ma": float(fast_ma.iloc[-1]),
                "slow_ma": float(slow_ma.iloc[-1]),
            }
        return "HOLD", 0.0, {"reason": "no_crossover"}


STRATEGY_FACTORIES = {
    "ma_crossover": lambda: MaCrossoverStrategy(),
    "macd": lambda: MACDStrategy(),
    "rsi": lambda: RSIStrategy(),
}

STRATEGY_META = [
    {"id": "ma_crossover", "name": "MA Crossover (7/25)", "description": "Moving average crossover strategy"},
    {"id": "macd", "name": "MACD (12/26/9)", "description": "MACD crossover strategy"},
    {"id": "rsi", "name": "RSI (14, 30/70)", "description": "Mean-reversion RSI strategy"},
]
