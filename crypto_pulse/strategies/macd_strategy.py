"""MACD Strategy Module (Moving Average Convergence Divergence)."""

import pandas as pd
from crypto_pulse.strategies.base import BaseStrategy, Tuple_Signal


def calculate_macd(
    prices: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9
) -> pd.DataFrame:
    """Calculates MACD line, signal line, and histogram."""
    ema_fast = prices.ewm(span=fast, adjust=False).mean()
    ema_slow = prices.ewm(span=slow, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    histogram = macd_line - signal_line

    return pd.DataFrame(
        {"macd": macd_line, "signal": signal_line, "histogram": histogram}
    )


class MACDStrategy(BaseStrategy):
    """MACD Crossover Trading Strategy."""

    def __init__(self, fast: int = 12, slow: int = 26, signal: int = 9):
        super().__init__(name="MACDStrategy")
        self.fast = fast
        self.slow = slow
        self.signal = signal

    def evaluate(self, df: pd.DataFrame) -> Tuple_Signal:
        if df.empty or "close" not in df.columns or len(df) < self.slow:
            return "HOLD", 0.0, {"reason": "Insufficient data"}

        macd_df = calculate_macd(
            df["close"], fast=self.fast, slow=self.slow, signal=self.signal
        )
        latest = macd_df.iloc[-1]
        prev = macd_df.iloc[-2]

        # Bullish Crossover: MACD crosses above signal line
        if prev["macd"] <= prev["signal"] and latest["macd"] > latest["signal"]:
            return "BUY", 0.85, {"macd": float(latest["macd"]), "signal": float(latest["signal"]), "cross": "BULLISH"}

        # Bearish Crossover: MACD crosses below signal line
        elif prev["macd"] >= prev["signal"] and latest["macd"] < latest["signal"]:
            return "SELL", 0.85, {"macd": float(latest["macd"]), "signal": float(latest["signal"]), "cross": "BEARISH"}

        return "HOLD", 0.0, {"macd": float(latest["macd"]), "signal": float(latest["signal"]), "cross": "NONE"}
