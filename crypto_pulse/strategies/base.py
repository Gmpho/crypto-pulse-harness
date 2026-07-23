"""Abstract Base Strategy Interface."""

from abc import ABC, abstractmethod
from typing import Literal, Dict, Any, Tuple
import pandas as pd

Tuple_Signal = Tuple[Literal["BUY", "SELL", "HOLD"], float, Dict[str, Any]]


class BaseStrategy(ABC):
    """Abstract Base Class for modular plug-in trading strategies."""

    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    def evaluate(self, df: pd.DataFrame) -> Tuple_Signal:
        """Evaluates OHLCV DataFrame and returns trade signal.

        Returns:
            ("BUY" | "SELL" | "HOLD", confidence_score, metadata)
        """
        pass

