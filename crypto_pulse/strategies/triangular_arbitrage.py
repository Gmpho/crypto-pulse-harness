"""Intra-Exchange Triangular Arbitrage Scanner & Strategy Module.

Designed for micro-budget ($30-$100) portfolios operating on CLOB CEX venues.
Uses high-precision Decimal arithmetic, 3-leg taker fee deduction, and net profit verification.
"""

from decimal import Decimal
import logging
from typing import Dict, Any, List, Optional, Tuple

logger = logging.getLogger(__name__)

# Default triangular triplets: (Leg1: ALT/USDT, Leg2: ALT/BTC, Leg3: BTC/USDT)
DEFAULT_TRIPLETS = [
    ("LTCUSDT", "LTCBTC", "BTCUSDT"),
    ("ETHUSDT", "ETHBTC", "BTCUSDT"),
    ("SOLUSDT", "SOLBTC", "BTCUSDT"),
    ("ADAUSDT", "ADABTC", "BTCUSDT"),
    ("LINKUSDT", "LINKBTC", "BTCUSDT"),
]


class TriangularArbitrageScanner:
    """Intra-exchange triangular arbitrage calculator with Decimal precision."""

    def __init__(
        self,
        starting_capital_usd: float = 30.0,
        taker_fee_pct: float = 0.00075,  # 0.075% taker fee per leg (Binance BNB tier)
        min_net_profit_pct: float = 0.0015,  # 0.15% clean net profit threshold
    ):
        self.starting_capital_usd = Decimal(str(starting_capital_usd))
        self.taker_fee_pct = Decimal(str(taker_fee_pct))
        self.fee_multiplier = Decimal("1.0") - self.taker_fee_pct
        self.min_net_profit_pct = Decimal(str(min_net_profit_pct))

    def evaluate_triplet(
        self,
        triplet: Tuple[str, str, str],
        prices: Dict[str, Dict[str, float]],
        capital_usd: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Evaluates a single triangular triplet for arbitrage opportunity.

        Args:
            triplet: Tuple of (Leg1, Leg2, Leg3), e.g. ("LTCUSDT", "LTCBTC", "BTCUSDT")
            prices: Map of pair -> {"ask": float, "bid": float}
            capital_usd: Optional custom capital allocation

        Returns:
            Dict containing opportunity evaluation metadata
        """
        leg1, leg2, leg3 = triplet
        if leg1 not in prices or leg2 not in prices or leg3 not in prices:
            return {"is_opportunity": False, "reason": "Missing price feed for triplet"}

        try:
            start_usd = Decimal(str(capital_usd)) if capital_usd else self.starting_capital_usd
            ask1 = Decimal(str(prices[leg1].get("ask", 0.0)))
            bid2 = Decimal(str(prices[leg2].get("bid", 0.0)))
            bid3 = Decimal(str(prices[leg3].get("bid", 0.0)))

            if ask1 <= 0 or bid2 <= 0 or bid3 <= 0:
                return {"is_opportunity": False, "reason": "Invalid non-positive price"}

            # Leg 1: USDT -> ALT (Buy ALT/USDT at Ask)
            alt_amt = (start_usd / ask1) * self.fee_multiplier

            # Leg 2: ALT -> BTC (Sell ALT/BTC at Bid)
            btc_amt = (alt_amt * bid2) * self.fee_multiplier

            # Leg 3: BTC -> USDT (Sell BTC/USDT at Bid)
            final_usd = (btc_amt * bid3) * self.fee_multiplier

            net_yield = final_usd - start_usd
            profit_pct = net_yield / start_usd

            is_opp = profit_pct >= self.min_net_profit_pct

            return {
                "is_opportunity": is_opp,
                "triplet": list(triplet),
                "starting_usd": float(start_usd),
                "final_usd": float(round(final_usd, 4)),
                "expected_yield_usd": float(round(net_yield, 4)),
                "profit_pct": float(round(profit_pct * Decimal("100"), 4)),
                "leg1_price": float(ask1),
                "leg2_price": float(bid2),
                "leg3_price": float(bid3),
                "leg1_qty": float(round(alt_amt, 6)),
                "leg2_qty": float(round(alt_amt, 6)),
                "leg3_qty": float(round(btc_amt, 6)),
                "reason": "PROFITABLE_ARBITRAGE_GAP" if is_opp else f"Yield {float(profit_pct*100):.3f}% < threshold",
            }
        except Exception as e:
            logger.error(f"Error evaluating triangular triplet {triplet}: {e}")
            return {"is_opportunity": False, "reason": f"Calculation error: {e}"}

    def scan_all_triplets(
        self,
        prices: Dict[str, Dict[str, float]],
        triplets: Optional[List[Tuple[str, str, str]]] = None,
        capital_usd: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        """Scans multiple triangular triplets and returns profitable opportunities."""
        target_triplets = triplets or DEFAULT_TRIPLETS
        results = []
        for triplet in target_triplets:
            res = self.evaluate_triplet(triplet, prices, capital_usd)
            if res.get("is_opportunity"):
                results.append(res)
        results.sort(key=lambda x: x.get("expected_yield_usd", 0.0), reverse=True)
        return results