# 💰 FundingRateArb

> Captures the **perpetual funding rate** by holding the spot side. When funding is deeply negative, longs are paid to hold spot; when deeply positive, it shorts spot into the crowd. Mirrors a delta-neutral funding harvest with a single spot leg.

**File:** `hummingbot_files/hummingbot_scripts/FundingRateArb.py`
**Type:** Arbitrage (funding-rate)
**Default exchanges:** `binance_paper_trade` (spot) ↔ `binance_perpetual` (perp) · **Default pair:** BTC-USDT

---

## 🎯 What It Does

Reads the current funding rate from the perpetual connector. When its absolute value clears `min_funding_rate`, it opens (or flips) a spot position in the direction that *collects* the funding:

- **Funding < 0** → signal `long_spot` → **buy** spot (longs get paid when funding is negative)
- **Funding > 0** → signal `short_spot` → **sell** spot (flip into the crowd earning positive funding)

The signal only changes on a **direction flip** — it will not re-trigger every tick while the same side is active.

---

## ⚙️ Configuration

| Field | Default | Prompt | Meaning |
|---|---|---|---|
| `spot_exchange` | `binance_paper_trade` | Spot exchange | Venue for the physical spot leg |
| `perp_exchange` | `binance_perpetual` | Perpetual exchange | Source of the funding rate |
| `trading_pair` | `BTC-USDT` | Trading pair | Instrument to trade |
| `min_funding_rate` | `0.0001` | Min absolute funding rate | Trigger threshold (`0.0001` = 0.01%) |
| `order_amount` | `0.001` | Order amount in base asset | Size of the spot order |

---

## ⚙️ How It Works

1. Fetch the **spot mid-price** and the **funding rate** for the pair.
2. If `abs(funding_rate) < min_funding_rate` → do nothing (fee drag too high relative to the harvest).
3. Compute the signal (`long_spot` / `short_spot`) and **skip if unchanged** since the last order.
4. Cancel any active orders on the pair, then place a **LIMIT** order at the spot mid:
   - negative funding → buy, positive funding → sell.
5. Log the rate and the placed order.

---

## ⚠️ Risk Notes

- ⛔ **Requires a real `binance_perpetual` connector** — it **cannot start without real perp API keys** (by design). `binance_paper_trade` alone is not enough.
- Only the spot leg is traded — this is a directional funding harvest, not a full delta-neutral hedge (no matching perp leg is opened).
- Funding rates only flip meaningfully at settlement times; this strategy is event-driven, not continuous.
- The funding value can be `None` when the perp connector is unavailable — the tick is skipped silently.

---

## 📚 Related

- [CrossExchangeArb](CrossExchangeArb.md) — arb the spot spread between venues
- [SmallBudgetTriangularArb](SmallBudgetTriangularArb.md) — arb within one venue
- [Strategy index](README.md)
