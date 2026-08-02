# 🔀 XAMM

> **Cross-Exchange Active Market Maker**: continuously quotes one side on each of two venues, always buying where the pair is *cheaper* and selling where it is *pricier*, capturing the cross-exchange skew while staying active on both books.

**File:** `hummingbot_files/hummingbot_scripts/XAMM.py`
**Type:** Cross-exchange market making
**Default exchanges:** `binance_paper_trade` (primary) ↔ `kucoin_paper_trade` (secondary) · **Default pair:** ETH-USDT

---

## 🎯 What It Does

Compares the mid-price on the primary exchange vs the secondary every tick. Whenever the skew clears `skew_threshold`, it cancels all resting orders and re-quotes in the direction that buys the cheap venue and sells the expensive one — with the sell quote pushed `min_spread` past mid to preserve margin.

---

## ⚙️ Configuration

| Field | Default | Prompt | Meaning |
|---|---|---|---|
| `primary_exchange` | `binance_paper_trade` | Primary exchange | First venue |
| `secondary_exchange` | `kucoin_paper_trade` | Secondary exchange | Second venue |
| `trading_pair` | `ETH-USDT` | Trading pair | Instrument |
| `order_amount` | `0.01` | Order amount in base | Size per side |
| `min_spread` | `0.002` | Min spread to quote (`0.002` = 0.2%) | Margin buffer on the sell leg |
| `skew_threshold` | `0.001` | Cross-exchange price diff threshold | Skew needed to switch direction |

---

## ⚙️ How It Works

1. Read mid-price on both venues; `diff = (primary − secondary) / secondary`.
2. **`diff > skew_threshold`** — primary is expensive:
   - cancel everything, **buy** on secondary @ its mid, **sell** on primary @ `primary × (1 − min_spread)`
3. **`diff < −skew_threshold`** — secondary is expensive:
   - cancel everything, **buy** on primary @ its mid, **sell** on secondary @ `secondary × (1 − min_spread)`
4. Neutral skew → leave the existing quotes alone.

The sell leg is always quoted `min_spread` below the current mid so a fill still books a profit after crossing the venues.

---

## ⚠️ Risk Notes

- **Direction flapping** — if the skew oscillates around the threshold, orders get cancelled and re-quoted repeatedly (fee churn). Consider widening `skew_threshold` relative to `min_spread`.
- **Sell-below-mid** — the sell leg is a **taker-friendly maker quote**; it only fills when the market moves against the venue.
- Both connectors must be connected; a missing one silently skips the tick.
- Unlike [CrossExchangeArb](CrossExchangeArb.md), this strategy is *always in the market* rather than firing only on a clean spread.

---

## 📚 Related

- [CrossExchangeArb](CrossExchangeArb.md) — opportunistic two-venue arb, not continuous quoting
- [FundingRateArb](FundingRateArb.md) — arb across spot and perp
- [Strategy index](README.md)
