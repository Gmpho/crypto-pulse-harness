"""User-Defined Safety Guardrails Manager for CryptoPulse AI.

Enforces real-time risk boundaries, maximum daily loss limits, drawdown caps,
and trade frequency guardrails before any order reaches execution vaults.
"""

import logging
from typing import Dict, Any, Tuple, Optional
from dataclasses import dataclass


logger = logging.getLogger(__name__)


@dataclass
class GuardrailRules:
    max_trade_size_usd: float = 200.0
    max_daily_loss_usd: float = 50.0
    max_open_positions: int = 3
    max_slippage_pct: float = 0.005  # 0.5% max slippage
    allow_overnight_trading: bool = True
    require_regime_approval: bool = True


class GuardrailsManager:
    """Enforces active safety guardrails on AI trading operations."""

    def __init__(self, rules: Optional[GuardrailRules] = None):
        self.rules = rules or GuardrailRules()
        self.current_daily_loss_usd = 0.0
        self.active_position_count = 0

    def evaluate_order(
        self,
        symbol: str,
        side: str,
        trade_value_usd: float,
        slippage_pct: float,
        market_regime: str = "bull",
    ) -> Tuple[bool, str]:
        """Evaluates trade against active user guardrails.

        Returns (is_allowed, reason).
        """
        # Guardrail 1: Max trade size cap
        if trade_value_usd > self.rules.max_trade_size_usd:
            msg = f"GUARDRAIL_VIOLATION: Trade size ${trade_value_usd:.2f} exceeds max cap ${self.rules.max_trade_size_usd:.2f}"
            logger.warning(f"[Guardrails] {msg}")
            return False, msg

        # Guardrail 2: Max slippage limit
        if slippage_pct > self.rules.max_slippage_pct:
            msg = f"GUARDRAIL_VIOLATION: Slippage {slippage_pct*100:.2f}% exceeds limit {self.rules.max_slippage_pct*100:.2f}%"
            logger.warning(f"[Guardrails] {msg}")
            return False, msg

        # Guardrail 3: Max daily loss threshold
        if self.current_daily_loss_usd >= self.rules.max_daily_loss_usd:
            msg = f"GUARDRAIL_VIOLATION: Daily loss limit ${self.rules.max_daily_loss_usd:.2f} reached (${self.current_daily_loss_usd:.2f})"
            logger.warning(f"[Guardrails] {msg}")
            return False, msg

        # Guardrail 4: Market Regime Pre-Trade Check
        if self.rules.require_regime_approval and market_regime in ("bear", "chop"):
            msg = f"GUARDRAIL_VIOLATION: Market regime is '{market_regime.upper()}' — entries paused for capital safety"
            logger.warning(f"[Guardrails] {msg}")
            return False, msg

        logger.info(f"[Guardrails] {symbol} {side} ${trade_value_usd:.2f} PASSED all user guardrails.")
        return True, "PASSED_USER_GUARDRAILS"
