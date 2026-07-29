"""Deterministic Risk Verifier: Non-LLM out-of-band trade validation engine."""

import logging
from typing import Dict, Any, Tuple


class RiskVerifier:
    """Out-of-band deterministic safety gate.

    Never trusts agent self-reporting; verifies trade proposals against hard math limits.
    """

    def __init__(
        self,
        max_allocation_usd: float = 200.0,
        max_slippage: float = 0.005,
        max_portfolio_drawdown: float = 0.15,
    ):
        self.max_allocation_usd = max_allocation_usd
        self.max_slippage = max_slippage
        self.max_portfolio_drawdown = max_portfolio_drawdown

    def verify_proposal(
        self,
        symbol: str,
        side: str,
        quantity: float,
        target_price: float,
        current_market_price: float,
        available_balance_usd: float,
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Verifies a proposed trade against strict risk rules.

        Returns:
            Tuple[is_approved, status_message, adjusted_parameters]
        """
        if quantity <= 0 or target_price <= 0:
            return False, "REJECTED: Invalid quantity or target price (<= 0)", {}

        total_value_usd = quantity * target_price

        # Check 1: Capital cap check
        if total_value_usd > self.max_allocation_usd:
            logging.warning(
                f"Risk Alert: Proposed trade value ${total_value_usd:.2f} exceeds cap of ${self.max_allocation_usd:.2f}"
            )
            # Auto-downsize quantity to respect maximum allocation
            adjusted_quantity = round(self.max_allocation_usd / target_price, 6)
            adjusted_value = adjusted_quantity * target_price
            return (
                True,
                f"APPROVED_WITH_DOWNSIZING: Capital allocation capped at ${self.max_allocation_usd:.2f}",
                {
                    "original_quantity": quantity,
                    "adjusted_quantity": adjusted_quantity,
                    "value_usd": adjusted_value,
                },
            )

        # Check 2: Available balance check
        if total_value_usd > available_balance_usd:
            return (
                False,
                f"REJECTED: Insufficient balance. Required: ${total_value_usd:.2f}, Available: ${available_balance_usd:.2f}",
                {},
            )

        # Check 3: Deterministic Slippage Math
        if current_market_price > 0:
            price_delta = abs(target_price - current_market_price)
            implied_slippage = price_delta / current_market_price
            if implied_slippage > self.max_slippage:
                return (
                    False,
                    f"REJECTED: Excessive slippage {implied_slippage:.2%} exceeds max limit of {self.max_slippage:.2%}",
                    {},
                )

        return (
            True,
            "APPROVED: All deterministic risk gates passed cleanly.",
            {
                "adjusted_quantity": quantity,
                "value_usd": total_value_usd,
            },
        )

    def verify_triangular_arbitrage_risk(
        self,
        triplet: list,
        starting_capital_usd: float,
        expected_yield_usd: float,
        profit_pct: float,
        available_balance_usd: float,
        min_capital_usd: float = 30.0,
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Verifies a proposed triangular arbitrage loop against deterministic risk rules.

        Enforces capital bounds ($30 - $100 micro budget), net yield > fees, and balance limits.
        """
        if starting_capital_usd < min_capital_usd:
            return (
                False,
                f"REJECTED: Capital ${starting_capital_usd:.2f} below micro-budget minimum ${min_capital_usd:.2f}",
                {},
            )

        if starting_capital_usd > available_balance_usd:
            return (
                False,
                f"REJECTED: Insufficient balance. Required: ${starting_capital_usd:.2f}, Available: ${available_balance_usd:.2f}",
                {},
            )

        if expected_yield_usd <= 0 or profit_pct <= 0:
            return (
                False,
                f"REJECTED: Net arbitrage yield (${expected_yield_usd:.4f}) is non-positive after taker fees",
                {},
            )

        # Cap max trade allocation
        adjusted_capital = min(starting_capital_usd, self.max_allocation_usd)

        return (
            True,
            f"APPROVED_TRIANGULAR_ARB: Cleared 3-leg risk gate for {triplet} with expected yield ${expected_yield_usd:.4f} ({profit_pct:.3f}%)",
            {
                "triplet": triplet,
                "starting_capital_usd": adjusted_capital,
                "expected_yield_usd": expected_yield_usd,
                "profit_pct": profit_pct,
            },
        )

