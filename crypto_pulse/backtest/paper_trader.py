"""Real-time Paper Trading Simulator."""

import logging
import time
from typing import Dict, Any, List


class PaperTrader:
    """Manages virtual wallet balances and trade history for paper trading mode."""

    def __init__(self, starting_balance_usd: float = 10000.0):
        self.usd_balance = starting_balance_usd
        self.positions: Dict[str, float] = {}
        self.trade_history: List[Dict[str, Any]] = []

    def get_portfolio_summary(self, current_prices: Dict[str, float]) -> Dict[str, Any]:
        """Calculates total portfolio value in USD."""
        positions_usd = 0.0
        for symbol, qty in self.positions.items():
            price = current_prices.get(symbol, 0.0)
            positions_usd += qty * price

        total_value = self.usd_balance + positions_usd
        return {
            "usd_balance": round(self.usd_balance, 2),
            "positions": dict(self.positions),
            "positions_value_usd": round(positions_usd, 2),
            "total_portfolio_usd": round(total_value, 2),
            "total_trades": len(self.trade_history),
        }

    def execute_paper_trade(
        self, symbol: str, side: str, quantity: float, price: float
    ) -> Dict[str, Any]:
        """Simulates paper execution with realistic order fill dynamics."""
        total_cost = quantity * price
        fee = total_cost * 0.001  # 0.1% fee simulation

        if side == "BUY":
            required = total_cost + fee
            if required > self.usd_balance:
                return {
                    "status": "REJECTED",
                    "reason": f"Insufficient USD balance (${self.usd_balance:.2f} < ${required:.2f})",
                }

            self.usd_balance -= required
            self.positions[symbol] = self.positions.get(symbol, 0.0) + quantity
        elif side == "SELL":
            current_qty = self.positions.get(symbol, 0.0)
            if quantity > current_qty:
                return {
                    "status": "REJECTED",
                    "reason": f"Insufficient position ({current_qty} < {quantity})",
                }

            self.positions[symbol] -= quantity
            if self.positions[symbol] <= 1e-8:
                del self.positions[symbol]

            net_proceeds = total_cost - fee
            self.usd_balance += net_proceeds

        record = {
            "timestamp": time.time(),
            "symbol": symbol,
            "side": side,
            "quantity": quantity,
            "price": price,
            "total_usd": total_cost,
            "fee_usd": fee,
            "receipt_id": f"PAPER_ORDER_{int(time.time() * 1000)}",
        }
        self.trade_history.append(record)
        logging.info(f"[PAPER TRADING] Executed {side} {quantity} {symbol} @ ${price:,.2f}")
        return {"status": "SUCCESS", "record": record}
