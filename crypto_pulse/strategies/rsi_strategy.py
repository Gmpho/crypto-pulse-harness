"""RSI Strategy Module (Relative Strength Index)."""

import pandas as pd
import numpy as np
from crypto_pulse.strategies.base import BaseStrategy, Tuple_Signal


def calculate_rsi(prices: pd.Series, period: int = 14) -> pd.Series:
    """Calculates Relative Strength Index (RSI) using pure pandas/numpy."""
    delta = prices.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)

    avg_gain = gain.rolling(window=period, min_periods=period).mean()
    avg_loss = loss.rolling(window=period, min_periods=period).mean()

    rs = avg_gain / (avg_loss + 1e-10)
    rsi = 100 - (100 / (1 + rs))
    return rsi.fillna(50.0)


class RSIStrategy(BaseStrategy):
    """RSI Trading Strategy.

    BUY when RSI < oversold (default 30)
    SELL when RSI > overbought (default 70)
    """

    def __init__(
        self, period: int = 14, overbought: float = 70.0, oversold: float = 30.0
    ):
        super().__init__(name="RSIStrategy")
        self.period = period
        self.overbought = overbought
        self.oversold = oversold

    def evaluate(self, df: pd.DataFrame) -> Tuple_Signal:
        if df.empty or "close" not in df.columns or len(df) < self.period:
            return "HOLD", 0.0, {"reason": "Insufficient data"}

        rsi_series = calculate_rsi(df["close"], period=self.period)
        latest_rsi = float(rsi_series.iloc[-1])

        if latest_rsi < self.oversold:
            confidence = min(1.0, (self.oversold - latest_rsi) / 20.0 + 0.5)
            return "BUY", round(confidence, 2), {"rsi": latest_rsi, "condition": "OVERSOLD"}
        elif latest_rsi > self.overbought:
            confidence = min(1.0, (latest_rsi - self.overbought) / 20.0 + 0.5)
            return "SELL", round(confidence, 2), {"rsi": latest_rsi, "condition": "OVERBOUGHT"}

        return "HOLD", 0.0, {"rsi": latest_rsi, "condition": "NEUTRAL"}
