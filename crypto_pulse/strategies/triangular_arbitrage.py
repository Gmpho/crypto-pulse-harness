"""Intra-Exchange Triangular Arbitrage Scanner & Strategy Module.

Designed for micro-budget ($30-$100) portfolios operating on CLOB CEX venues.
Uses high-precision Decimal arithmetic, 3-leg taker fee deduction, and net profit verification.

Both the forward loop (USDT -> ALT -> BTC -> USDT) and the reverse loop
(USDT -> BTC -> ALT -> USDT) are evaluated for every triplet. Real order-book
cross-rate skews can make only one direction profitable, so scanning both
directions is what prevents a scanner from missing genuine opportunities.
"""

from decimal import Decimal
import logging
from typing import Dict, Any, List, Optional, Tuple

logger = logging.getLogger(__name__)

# Default triangular triplets: (Leg1: ALT/USDT, Leg2: ALT/BTC, Leg3: BTC/USDT).
# All pairs below are verified live Binance symbols (checked 2026-08-04), so a
# wider universe — large caps, mid caps and stablecoin-adjacent pairs — is
# scanned instead of only the 5 most-arbitraged BTC majors. Wider-spread
# mid-caps can clear the 3-leg taker-fee hurdle when the majors cannot.
DEFAULT_TRIPLETS = [
    # Large caps (BTC-quoted, deepest liquidity)
    ("ETHUSDT", "ETHBTC", "BTCUSDT"),
    ("SOLUSDT", "SOLBTC", "BTCUSDT"),
    ("BNBUSDT", "BNBBTC", "BTCUSDT"),
    ("XRPUSDT", "XRPBTC", "BTCUSDT"),
    ("DOGEUSDT", "DOGEBTC", "BTCUSDT"),
    # Mid caps (wider spreads -> larger cross-rate discrepancies)
    ("ADAUSDT", "ADABTC", "BTCUSDT"),
    ("LINKUSDT", "LINKBTC", "BTCUSDT"),
    ("LTCUSDT", "LTCBTC", "BTCUSDT"),
    ("AVAXUSDT", "AVAXBTC", "BTCUSDT"),
    ("DOTUSDT", "DOTBTC", "BTCUSDT"),
    ("ATOMUSDT", "ATOMBTC", "BTCUSDT"),
    ("TRXUSDT", "TRXBTC", "BTCUSDT"),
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

    def _evaluate_forward(
        self, triplet: Tuple[str, str, str], prices: Dict[str, Dict[str, float]], start_usd: Decimal
    ) -> Dict[str, Any]:
        """USDT -> ALT -> BTC -> USDT.

        Leg 1: buy ALT/USDT at ask
        Leg 2: sell ALT/BTC at bid
        Leg 3: sell BTC/USDT at bid
        """
        leg1, leg2, leg3 = triplet
        ask1 = Decimal(str(prices[leg1].get("ask", 0.0)))
        bid2 = Decimal(str(prices[leg2].get("bid", 0.0)))
        bid3 = Decimal(str(prices[leg3].get("bid", 0.0)))

        if ask1 <= 0 or bid2 <= 0 or bid3 <= 0:
            return {"is_opportunity": False, "reason": "Invalid non-positive price"}

        # Gross (pre-fee) final to report the raw cross-rate gap.
        gross_final = (start_usd / ask1) * bid2 * bid3
        gross_pct = (gross_final - start_usd) / start_usd * Decimal("100")

        # Net after per-leg taker fees, chained through each leg (compounding).
        alt_amt = (start_usd / ask1) * self.fee_multiplier
        btc_amt = alt_amt * bid2 * self.fee_multiplier
        final_usd = btc_amt * bid3 * self.fee_multiplier
        net_yield = final_usd - start_usd
        net_pct = net_yield / start_usd * Decimal("100")

        return {
            "direction": "forward",
            "leg1_qty": float(alt_amt),
            "leg2_qty": float(btc_amt),
            "leg3_qty": float(btc_amt),
            "leg1_price": float(ask1),
            "leg2_price": float(bid2),
            "leg3_price": float(bid3),
            "final_usd": float(round(final_usd, 4)),
            "expected_yield_usd": float(round(net_yield, 4)),
            "profit_pct": float(round(net_pct, 4)),
            "gap_before_fees_pct": float(round(gross_pct, 4)),
        }

    def _evaluate_reverse(
        self, triplet: Tuple[str, str, str], prices: Dict[str, Dict[str, float]], start_usd: Decimal
    ) -> Dict[str, Any]:
        """USDT -> BTC -> ALT -> USDT (reverse loop).

        Leg 1: buy BTC/USDT at ask
        Leg 2: buy ALT/BTC at ask (sell BTC, receive ALT)
        Leg 3: sell ALT/USDT at bid
        """
        leg1, leg2, leg3 = triplet
        ask3 = Decimal(str(prices[leg3].get("ask", 0.0)))
        ask2 = Decimal(str(prices[leg2].get("ask", 0.0)))
        bid1 = Decimal(str(prices[leg1].get("bid", 0.0)))

        if ask3 <= 0 or ask2 <= 0 or bid1 <= 0:
            return {"is_opportunity": False, "reason": "Invalid non-positive price"}

        # Gross (pre-fee) final to report the raw cross-rate gap.
        gross_final = (start_usd / ask3) / ask2 * bid1
        gross_pct = (gross_final - start_usd) / start_usd * Decimal("100")

        # Net after per-leg taker fees, chained through each leg (compounding).
        btc_amt = (start_usd / ask3) * self.fee_multiplier
        alt_amt = btc_amt / ask2 * self.fee_multiplier
        final_usd = alt_amt * bid1 * self.fee_multiplier
        net_yield = final_usd - start_usd
        net_pct = net_yield / start_usd * Decimal("100")

        return {
            "direction": "reverse",
            "leg1_qty": float(btc_amt),
            "leg2_qty": float(alt_amt),
            "leg3_qty": float(alt_amt),
            "leg1_price": float(ask3),
            "leg2_price": float(ask2),
            "leg3_price": float(bid1),
            "final_usd": float(round(final_usd, 4)),
            "expected_yield_usd": float(round(net_yield, 4)),
            "profit_pct": float(round(net_pct, 4)),
            "gap_before_fees_pct": float(round(gross_pct, 4)),
        }

    def evaluate_triplet(
        self,
        triplet: Tuple[str, str, str],
        prices: Dict[str, Dict[str, float]],
        capital_usd: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Evaluates a single triangular triplet for arbitrage opportunity.

        Both the forward (USDT -> ALT -> BTC -> USDT) and reverse
        (USDT -> BTC -> ALT -> USDT) loops are evaluated. Whichever direction
        yields the higher net profit is returned with its ``direction`` tag, so
        a reverse-skewed cross-rate is never missed.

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
            if start_usd <= 0:
                return {"is_opportunity": False, "reason": "Invalid non-positive starting capital"}

            forward = self._evaluate_forward(triplet, prices, start_usd)
            reverse = self._evaluate_reverse(triplet, prices, start_usd)

            # If a direction lacked a valid price feed, defer to the other.
            if "profit_pct" not in forward and "profit_pct" in reverse:
                forward = reverse
            if "profit_pct" not in reverse and "profit_pct" in forward:
                reverse = forward

            if "profit_pct" not in forward and "profit_pct" not in reverse:
                return {"is_opportunity": False, "reason": "Invalid non-positive price"}

            # Prefer the direction with the higher net yield.
            best = forward if forward["profit_pct"] >= reverse["profit_pct"] else reverse

            is_opp = best["profit_pct"] >= float(self.min_net_profit_pct * Decimal("100"))

            return {
                "is_opportunity": is_opp,
                "triplet": list(triplet),
                "starting_usd": float(start_usd),
                **best,
                "reason": (
                    "PROFITABLE_ARBITRAGE_GAP"
                    if is_opp
                    else (
                        f"Yield {best['profit_pct']:.3f}% < threshold "
                        f"{float(self.min_net_profit_pct)*100:.3f}% (gross {best['gap_before_fees_pct']:.3f}%)"
                    )
                ),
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