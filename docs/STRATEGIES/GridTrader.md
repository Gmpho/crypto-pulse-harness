# 📊 GridTrader

> Places a **symmetric ladder of limit orders** around the current mid-price and holds them until they fill. A classic range-bound grid: buy orders below mid, sell orders above mid, spaced by a fixed percentage.

**File:** `hummingbot_files/hummingbot_scripts/GridTrader.py`
**Type:** Market making / grid
**Default exchange:** `binance_paper_trade` · **Default pair:** ETH-USDT

---

## 🎯 What It Does

On the first tick, computes `2 × grid_levels` limit orders around the mid-price — one buy and one sell at each level — and places them all at once. Orders are **not rebalanced or refreshed**; once placed, they rest until filled or cancelled externally.

---

## ⚙️ Configuration

| Field | Default | Prompt | Meaning |
|---|---|---|---|
| `exchange` | `binance_paper_trade` | Exchange to trade on | Venue |
| `trading_pair` | `ETH-USDT` | Trading pair | Instrument |
| `grid_levels` | `5` | Number of grid levels per side | Buy/sell ladder depth |
| `grid_spread_pct` | `0.01` | Spread between grid levels (`0.01` = 1%) | Percentage gap between rungs |
| `order_per_grid` | `0.01` | Order amount per grid level (in base asset) | Size of each rung |

---

## ⚙️ How It Works

1. Wait for `ready_to_trade` and a valid mid-price.
2. If no levels have been placed yet, build the ladder:
   - For level `i` in `1..grid_levels`:
     - **Buy** at `mid × (1 − grid_spread_pct × i)`
     - **Sell** at `mid × (1 + grid_spread_pct × i)`
3. Place all `2 × grid_levels` LIMIT orders in one tick, recording each as a `GridLevel`.
4. `format_status` reports the pair, exchange, and how many levels are placed.

With defaults on a `1000.00` mid: buys at `990/980/970/960/950`, sells at `1010/1020/1030/1040/1050`.

---

## ⚠️ Risk Notes

- **One-shot placement** — the grid is built once; filled rungs are not replaced. If the market trends hard, filled buys are not re-sold by the grid.
- **Range assumption** — profits come from mean-reversion between the rungs; a one-way market leaves a skewed inventory.
- Amounts are per-rung in the **base asset**, so total exposure = `2 × grid_levels × order_per_grid` (if every rung fills).

---

## 📚 Related

- [CLOBMarketMaking](CLOBMarketMaking.md) — layered quotes that *refresh* on a timer
- [DataDrivenDMan](DataDrivenDMan.md) — spread that adapts to order-book imbalance
- [Strategy index](README.md)
