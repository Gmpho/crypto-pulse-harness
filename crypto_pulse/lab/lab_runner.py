"""Paper Lab runner — self-contained sandbox bot.

Deliberately imports NOTHING from crypto_pulse.swarm, crypto_pulse.bot,
crypto_pulse.mcp.binance_server, or crypto_pulse.devops.verifier so the
live trading pipeline can never be reached from the lab.
"""

import logging
from typing import Any, Dict

import pandas as pd

from crypto_pulse.mcp.coingecko_server import CoinGeckoMCPServer
from crypto_pulse.lab.paper_trader import LabPaperTrader
from crypto_pulse.lab.registry import STRATEGY_FACTORIES

logger = logging.getLogger(__name__)


class LabRunner:
    """Runs one paper iteration: signal -> lab risk gate -> paper fill."""

    def __init__(self, trader: LabPaperTrader, coingecko: CoinGeckoMCPServer):
        self.trader = trader
        self.coingecko = coingecko

    @staticmethod
    def _sparkline_to_df(sparkline) -> pd.DataFrame:
        if not sparkline or len(sparkline) < 2:
            return pd.DataFrame({"close": []})
        return pd.DataFrame({"close": [float(p) for p in sparkline]})

    async def run_iteration(
        self,
        coin_id: str = "bitcoin",
        strategy_id: str = "ma_crossover",
        allocation_pct: float = 0.25,
    ) -> Dict[str, Any]:
        if strategy_id not in STRATEGY_FACTORIES:
            return {"status": "ERROR", "reason": f"Unknown strategy: {strategy_id}"}

        snapshot = await self.coingecko.fetch_market_snapshot(coin_id)
        current_price = float(snapshot.get("price_usd", 0.0))
        if current_price <= 0:
            return {"status": "ERROR", "reason": "No usable market price"}

        sparkline = snapshot.get("sparkline", [])
        df = self._sparkline_to_df(sparkline)
        if df.empty:
            return {"status": "ERROR", "reason": "No price history available for signal"}

        strategy = STRATEGY_FACTORIES[strategy_id]()
        signal, confidence, meta = strategy.evaluate(df)

        symbol = f"{str(snapshot.get('symbol', 'BTC')).upper()}USDT"
        trades: list = []
        events: list = []

        if signal == "BUY":
            budget = self.trader.usd_balance * allocation_pct
            qty = budget / current_price
            result = self.trader.execute_paper_trade(symbol, "BUY", qty, current_price)
            trades.append(result)
            events.append(f"{strategy_id}: BUY signal (conf {confidence:.2f}) -> {result.get('status')}")
        elif signal == "SELL":
            for held_symbol, qty in list(self.trader.positions.items()):
                result = self.trader.execute_paper_trade(held_symbol, "SELL", qty, current_price)
                trades.append(result)
                events.append(f"{strategy_id}: SELL {held_symbol} -> {result.get('status')}")
        else:
            events.append(f"{strategy_id}: HOLD (no entry/exit signal)")

        summary = self.trader.get_portfolio_summary({symbol: current_price})
        summary.update(
            {
                "coin_id": coin_id,
                "symbol": symbol,
                "price_usd": round(current_price, 8),
                "signal": signal,
                "confidence": round(confidence, 3),
                "strategy_id": strategy_id,
                "events": events,
                "trades": trades,
                "live_floor_note": (
                    f"Live Binance spot rejects orders below ${self.trader.min_notional_usd:.2f} — "
                    "hunting mode lets this virtual account trade below the floor for practice."
                ),
            }
        )
        return {"status": "SUCCESS", **summary}
