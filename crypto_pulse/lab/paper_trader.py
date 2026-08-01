"""Lab Paper Trader — isolated virtual wallet for the Paper Lab sandbox.

Fully self-contained. Deliberately imports nothing from the live trading
pipeline (swarm / bot / binance server / verifier).
"""

import json
import logging
import os
import time
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


class LabPaperTrader:
    """Virtual wallet persisted to a JSON snapshot file.

    Hunting mode by default: no minimum order size is enforced so a small
    virtual balance (e.g. $2.77) can actually trade and grow. The real
    Binance floor is surfaced as an awareness flag, not a blocker.
    """

    def __init__(
        self,
        starting_balance_usd: float = 2.77,
        fee_pct: float = 0.001,
        min_notional_usd: float = 5.0,
        state_file: str = "lab_paper_account.json",
        enforce_min_notional: bool = False,
    ):
        self.starting_balance_usd = starting_balance_usd
        self.fee_pct = fee_pct
        self.min_notional_usd = min_notional_usd
        self.state_file = state_file
        self.enforce_min_notional = enforce_min_notional
        self.usd_balance = starting_balance_usd
        self.positions: Dict[str, float] = {}
        self.cost_basis: Dict[str, float] = {}
        self.trade_history: List[Dict[str, Any]] = []
        self._load()

    # ── persistence ──────────────────────────────────────────────
    def _load(self) -> None:
        if not os.path.exists(self.state_file):
            return
        try:
            with open(self.state_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.usd_balance = float(data.get("usd_balance", self.starting_balance_usd))
            self.positions = {k: float(v) for k, v in data.get("positions", {}).items()}
            self.cost_basis = {k: float(v) for k, v in data.get("cost_basis", {}).items()}
            self.trade_history = data.get("trade_history", [])
            logger.info(f"[PAPER LAB] restored account from {self.state_file}")
        except Exception as e:
            logger.warning(f"[PAPER LAB] failed to load state file {self.state_file}: {e}")

    def _save(self) -> None:
        try:
            with open(self.state_file, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "starting_balance_usd": self.starting_balance_usd,
                        "usd_balance": round(self.usd_balance, 10),
                        "positions": self.positions,
                        "cost_basis": self.cost_basis,
                        "trade_history": self.trade_history,
                    },
                    f,
                    indent=2,
                )
        except Exception as e:
            logger.warning(f"[PAPER LAB] failed to save state file {self.state_file}: {e}")

    # ── portfolio ────────────────────────────────────────────────
    def get_portfolio_summary(self, current_prices: Dict[str, float]) -> Dict[str, Any]:
        positions_usd = 0.0
        position_details = {}
        for symbol, qty in self.positions.items():
            price = current_prices.get(symbol, 0.0)
            value_usd = qty * price
            positions_usd += value_usd
            basis = self.cost_basis.get(symbol, 0.0)
            pnl = value_usd - basis
            pnl_pct = (pnl / basis * 100.0) if basis else 0.0
            position_details[symbol] = {
                "symbol": symbol,
                "amount": round(qty, 10),
                "avg_price": round(basis / qty, 8) if qty else 0.0,
                "value_usd": round(value_usd, 8),
                "pnl_usd": round(pnl, 8),
                "pnl_pct": round(pnl_pct, 2),
            }

        total_value = self.usd_balance + positions_usd
        total_pnl = total_value - self.starting_balance_usd
        total_pnl_pct = (total_pnl / self.starting_balance_usd) * 100.0 if self.starting_balance_usd else 0.0

        return {
            "mode": "paper_hunting",
            "usd_balance": round(self.usd_balance, 8),
            "starting_balance_usd": round(self.starting_balance_usd, 8),
            "positions": position_details,
            "positions_value_usd": round(positions_usd, 8),
            "total_portfolio_usd": round(total_value, 8),
            "total_pnl_usd": round(total_pnl, 8),
            "total_pnl_pct": round(total_pnl_pct, 2),
            "total_trades": len(self.trade_history),
            "fee_pct": self.fee_pct,
            "min_notional_usd": self.min_notional_usd,
            "enforce_min_notional": self.enforce_min_notional,
            "live_floor_usd": self.min_notional_usd,
        }

    # ── fills ────────────────────────────────────────────────────
    def execute_paper_trade(
        self, symbol: str, side: str, quantity: float, price: float
    ) -> Dict[str, Any]:
        if quantity <= 0 or price <= 0:
            return {"status": "REJECTED", "reason": "Invalid quantity or price (<= 0)"}

        total_cost = quantity * price
        fee = total_cost * self.fee_pct

        if side == "BUY":
            required = total_cost + fee
            if required > self.usd_balance:
                return {
                    "status": "REJECTED",
                    "reason": f"Insufficient virtual balance (${self.usd_balance:.2f} < ${required:.2f})",
                }
            self.usd_balance -= required
            self.positions[symbol] = self.positions.get(symbol, 0.0) + quantity
            self.cost_basis[symbol] = self.cost_basis.get(symbol, 0.0) + required
        elif side == "SELL":
            current_qty = self.positions.get(symbol, 0.0)
            if quantity > current_qty:
                return {
                    "status": "REJECTED",
                    "reason": f"Insufficient position ({current_qty} < {quantity})",
                }
            self.positions[symbol] = current_qty - quantity
            basis_reduction = (self.cost_basis.get(symbol, 0.0) / current_qty) * quantity if current_qty else 0.0
            self.cost_basis[symbol] = max(0.0, self.cost_basis.get(symbol, 0.0) - basis_reduction)
            if self.positions[symbol] <= 1e-10:
                del self.positions[symbol]
                self.cost_basis.pop(symbol, None)
            net_proceeds = total_cost - fee
            self.usd_balance += net_proceeds
        else:
            return {"status": "REJECTED", "reason": f"Unknown side: {side}"}

        record = {
            "timestamp": round(time.time(), 3),
            "symbol": symbol,
            "side": side,
            "qty": round(quantity, 10),
            "price_usd": round(price, 8),
            "total_usd": round(total_cost, 8),
            "fee_usd": round(fee, 8),
            "receipt_id": f"PAPER_LAB_{int(time.time() * 1000)}",
        }
        self.trade_history.append(record)
        self._save()
        logger.info(f"[PAPER LAB] {side} {quantity} {symbol} @ ${price:.6f}")
        return {"status": "SUCCESS", "record": record}

    def reset(self) -> Dict[str, Any]:
        self.usd_balance = self.starting_balance_usd
        self.positions = {}
        self.cost_basis = {}
        self.trade_history = []
        self._save()
        logger.info("[PAPER LAB] account reset to starting balance")
        return self.get_portfolio_summary({})
