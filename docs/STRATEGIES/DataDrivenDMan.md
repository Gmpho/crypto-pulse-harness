# 🧠 DataDrivenDMan

> A **dynamic market maker** (DMan) that reads the order book and **widens its spread against the flow**: when buys dominate the top-10 book levels, it quotes closer on the bid and farther on the ask, and vice-versa — adapting to expected short-term direction instead of quoting symmetric static spreads.

**File:** `hummingbot_files/hummingbot_scripts/DataDrivenDMan.py`
**Type:** Market making (data-driven)
**Default exchange:** `binance_paper_trade` · **Default pair:** ETH-USDT

---

## 🎯 What It Does

On each refresh interval it cancels all active orders, computes a **book imbalance** (top-10 bid size vs ask size), and quotes one bid + one ask whose spreads are skewed by that imbalance:

- **Imbalance strongly positive** (buy pressure) → tighten the bid, widen the ask
- **Imbalance strongly negative** (sell pressure) → tighten the ask, widen the bid
- **Neutral** → symmetric base spread

---

## ⚙️ Configuration

| Field | Default | Prompt | Meaning |
|---|---|---|---|
| `exchange` | `binance_paper_trade` | Exchange | Venue |
| `trading_pair` | `ETH-USDT` | Trading pair | Instrument |
| `order_amount` | `0.01` | Order amount in base | Size per side |
| `base_spread` | `0.003` | Base spread (`0.003` = 0.3%) | Spread when the book is neutral |
| `imbalance_threshold` | `0.2` | Order book imbalance threshold | |imbalance| above this triggers skewing |
| `refresh_interval_sec` | `30.0` | Cancel/replace interval in seconds | Re-quote cadence |

---

## ⚙️ How It Works

1. On the refresh timer, cancel all active orders on the pair.
2. Compute imbalance `= (Σbids − Σasks) / (Σbids + Σasks)` over the **top 10 bid/ask levels**.
3. `spread_mult = 1 + |imbalance| × 2` — the counter-side spread is widened proportionally to pressure.
   - `imbalance > threshold` → `bid = base`, `ask = base × spread_mult`
   - `imbalance < −threshold` → `bid = base × spread_mult`, `ask = base`
   - otherwise → both = `base`
4. Place the **bid** at `mid × (1 − bid_spread)` and **ask** at `mid × (1 + ask_spread)`.

Imbalance is capped at ±1 by construction, so `spread_mult` ranges `1.0 → 3.0` (worst case counter-side spread = 3× base).

---

## ⚠️ Risk Notes

- **Top-10 book only** — large hidden or deeper levels are invisible to the imbalance metric.
- **Skewing can chase momentum** — in a fast trend the book imbalance lags, so the widened side is often the one that gets run over.
- Refresh cadence matters: too fast → fee churn, too slow → stale skew. Default 30s is a reasonable middle ground.

---

## 📚 Related

- [CLOBMarketMaking](CLOBMarketMaking.md) — layered quotes with static symmetric spreads
- [GridTrader](GridTrader.md) — a fixed ladder that never re-quotes
- [Strategy index](README.md)
