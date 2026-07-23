"""Ensemble Multi-Indicator Strategy."""

import pandas as pd
from crypto_pulse.strategies.base import BaseStrategy, Tuple_Signal
from crypto_pulse.strategies.rsi_strategy import RSIStrategy
from crypto_pulse.strategies.macd_strategy import MACDStrategy


class EnsembleStrategy(BaseStrategy):
    """Combines RSI and MACD indicators to produce weighted alpha signals."""

    def __init__(self):
        super().__init__(name="EnsembleStrategy")
        self.rsi_strat = RSIStrategy()
        self.macd_strat = MACDStrategy()

    def evaluate(self, df: pd.DataFrame) -> Tuple_Signal:
        rsi_signal, rsi_conf, rsi_meta = self.rsi_strat.evaluate(df)
        macd_signal, macd_conf, macd_meta = self.macd_strat.evaluate(df)

        scores = {"BUY": 0.0, "SELL": 0.0, "HOLD": 0.0}
        scores[rsi_signal] += rsi_conf * 0.5
        scores[macd_signal] += macd_conf * 0.5

        winning_signal = max(scores, key=scores.get)
        confidence = round(scores[winning_signal], 2)

        if winning_signal != "HOLD" and confidence >= 0.4:
            return winning_signal, confidence, {
                "rsi_meta": rsi_meta,
                "macd_meta": macd_meta,
                "confidence": confidence,
            }

        return "HOLD", 0.0, {"rsi_meta": rsi_meta, "macd_meta": macd_meta}
