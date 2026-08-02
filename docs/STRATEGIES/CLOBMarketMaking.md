# 🧱 CLOBMarketMaking

> Classic **layered order-book market making**: quotes a ladder of bids and asks around the mid-price and **cancels-and-replaces** the whole ladder every `refresh_interval_sec`, sized to fit small balances.

**File:** `hummingbot_files/hummingbot_scripts/CLOBMarketMaking.py`
**Type:** Market making (layered CLOB)
**Default exchange:** `binance_paper_trade` · **Default pair:** ETH-USDT

---

## 🎯 What It Does

Every refresh interval, cancels all active orders on the pair and re-quotes `levels` bid/ask rungs on either side of the mid. The ladder steps out symmetrically by the bid/ask spread percentage, so each rung is further from the mid than the last.

---

## ⚙️ Configuration

| Field | Default | Prompt | Meaning |
|---|---|---|---|
| `exchange` | `binance_paper_trade` | Exchange | Venue |
| `trading_pair` | `ETH-USDT` | Trading pair | Instrument |
| `bid_spread_pct` | `0.005` | Bid spread (`0.005` = 0.5%) | First bid's distance from mid |
| `ask_spread_pct` | `0.005` | Ask spread (`0.005` = 0.5%) | First ask's distance from mid |
| `order_amount` | `0.00015` | Order amount in base (fits small balances) | Size per rung |
| `levels` | `3` | Layered order levels per side | Ladder depth per side |
| `refresh_interval_sec` | `30.0` | Cancel/replace interval in seconds | Re-quote cadence |

---

## ⚙️ How It Works

1. Each tick, if `now − last_refresh ≥ refresh_interval_sec`:
2. **Cancel all active orders** on the pair.
3. For level `i` in `1..levels`:
   - **Bid** at `mid × (1 − bid_spread_pct × i)`
   - **Ask** at `mid × (1 + ask_spread_pct × i)`
4. Place all `2 × levels` LIMIT orders, log the ladder, and reset the refresh clock.

With defaults on a `1000.00` mid: bids at `995/990/985`, asks at `1005/1010/1015`.

---

## ⚠️ Risk Notes

- **Cancel/replace churn** — full ladder re-quote every interval; in fast markets this can race fills and fee exposure.
- **Symmetric by default** — set `bid_spread_pct ≠ ask_spread_pct` to skew inventory.
- The default `order_amount` (`0.00015`) is deliberately tiny for small balances; scale it to your inventory.
- Fills are **not rebalanced** within an interval — only the timer triggers re-quoting.

---

## 📚 Related

- [GridTrader](GridTrader.md) — static grid that never refreshes
- [DataDrivenDMan](DataDrivenDMan.md) — same refresh pattern but spreads react to order-book imbalance
- [Strategy index](README.md)
