"""Bear Market Shield — Automated circuit breaker for systemic market downturns."""

import logging
from enum import Enum
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)


class RegimeStance(Enum):
    BULLISH = "bullish"
    BEARISH = "bearish"
    DEFENSIVE = "defensive"
    CHOP = "chop"
    NEUTRAL = "neutral"


@dataclass
class ShieldStatus:
    active: bool = False
    stance: RegimeStance = RegimeStance.NEUTRAL
    confidence: float = 0.0
    triggered_at_usd: Optional[float] = None
    reason: str = ""
    halted_buy_orders: int = 0
    halted_strategies: list[str] = field(default_factory=list)


class BearMarketShield:
    """Sub-200ms circuit breaker that halts buy orders during systemic downturns.

    Integrates RegimeFilter output (Node 1) with the RiskVerifier (Node 3)
    to produce an immediate defensive response. Standalone fallback logic
    uses price drawdown and volatility thresholds when regime API is unavailable.
    """

    def __init__(
        self,
        drawdown_threshold_pct: float = 5.0,
        volatility_spike_threshold_pct: float = 8.0,
        max_sequential_drops: int = 3,
    ):
        self.drawdown_threshold_pct = drawdown_threshold_pct
        self.volatility_spike_threshold_pct = volatility_spike_threshold_pct
        self.max_sequential_drops = max_sequential_drops
        self.status = ShieldStatus()
        self._price_history: list[float] = []
        self._consecutive_drops = 0

    def evaluate_regime(self, stance: RegimeStance, confidence: float) -> ShieldStatus:
        if stance in (RegimeStance.BEARISH, RegimeStance.DEFENSIVE) and confidence > 0.6:
            self.status.active = True
            self.status.stance = stance
            self.status.confidence = confidence
            self.status.reason = f"Regime {stance.value} detected (confidence: {confidence:.2f})"
            logger.warning(f"Bear Market Shield ACTIVE: {self.status.reason}")
        else:
            self.status.active = False
            self.status.stance = stance
            self.status.confidence = confidence
            self.status.reason = "Standing by — no defensive trigger"
        return self.status

    def evaluate_price_action(self, current_price: float) -> ShieldStatus:
        drawdown_pct = self._compute_drawdown(current_price)
        volatility_pct = self._estimate_volatility(current_price)

        if drawdown_pct >= self.drawdown_threshold_pct:
            self._consecutive_drops += 1
        else:
            self._consecutive_drops = 0

        if self._consecutive_drops >= self.max_sequential_drops or volatility_pct >= self.volatility_spike_threshold_pct:
            self.status.active = True
            self.status.stance = RegimeStance.DEFENSIVE
            self.status.confidence = min(0.95, 0.5 + drawdown_pct / 100)
            self.status.reason = (
                f"Price action triggered: {drawdown_pct:.1f}% drawdown, "
                f"{volatility_pct:.1f}% volatility, "
                f"{self._consecutive_drops} consecutive drops"
            )
            logger.warning(f"Bear Market Shield ACTIVE (price action): {self.status.reason}")
        else:
            self.status.active = False

        self._price_history.append(current_price)
        if len(self._price_history) > 50:
            self._price_history.pop(0)

        return self.status

    def halt_buy_orders(self) -> list[str]:
        halted = [s for s in self.status.halted_strategies]
        self.status.halted_buy_orders += 1
        return halted

    def add_strategy(self, name: str):
        if name not in self.status.halted_strategies:
            self.status.halted_strategies.append(name)

    def remove_strategy(self, name: str):
        if name in self.status.halted_strategies:
            self.status.halted_strategies.remove(name)

    def reset(self):
        self.status = ShieldStatus()
        self._price_history.clear()
        self._consecutive_drops = 0

    def _compute_drawdown(self, current_price: float) -> float:
        if not self._price_history:
            return 0.0
        peak = max(self._price_history)
        if peak == 0:
            return 0.0
        return max(0.0, (peak - current_price) / peak * 100)

    def _estimate_volatility(self, current_price: float) -> float:
        if not self._price_history:
            return 0.0
        prices = self._price_history + [current_price]
        if len(prices) < 2:
            return 0.0
        changes = [abs(prices[i] - prices[i - 1]) / prices[i - 1] * 100 for i in range(1, len(prices))]
        return sum(changes) / len(changes)
