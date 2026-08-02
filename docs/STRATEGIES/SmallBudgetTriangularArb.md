# 🔁 SmallBudgetTriangularArb

> Triangular arbitrage on a **single exchange**, sized for small balances ($30/loop default). Cycles through three legs (LTC → BTC → USDT or the reverse) to lock in a net profit after fees.

**File:** `hummingbot_files/hummingbot_scripts/SmallBudgetTriangularArb.py`
**Type:** Arbitrage (intra-exchange)
**Default exchange:** `binance_paper_trade` · **Pairs:** LTC-USDT, LTC-BTC, BTC-USDT

---

## 🎯 What It Does

Watches six quotes across the three pairs of the **LTC-BTC-USDT triangle** on one exchange. When either loop yields a net return at or above `min_profitability` (after a 3× 0.1% fee assumption), it fires the three market legs to close the loop:

- **Forward** `LTC → BTC → USDT` — buy LTC-USDT, sell LTC-BTC, sell BTC-USDT
- **Reverse** `USDT → BTC → LTC → USDT` — buy BTC-USDT, buy LTC-BTC, sell LTC-USDT

Every leg runs through `budget_checker.adjust_candidate` so it never over-commits the available balance.

---

## ⚙️ Configuration

| Field | Default | Prompt | Meaning |
|---|---|---|---|
| `exchange` | `binance_paper_trade` | Exchange to trade on | Venue for all three legs |
| `min_profitability` | `0.004` | Min net profitability | Minimum net return to fire a loop (`0.004` = 0.4%) |
| `order_amount_usd` | `30` | Capital per triangular loop in quote asset (USDT) | Capital deployed per loop, in the quote asset |

Fixed constants:
- `FEE_RATE = 0.001` — applied on every leg (3 legs → ~0.3% round-trip cost).

---

## ⚙️ How It Works

1. **Quote six prices** each tick:
   - Forward legs: `LTC-USDT` ask, `LTC-BTC` bid, `BTC-USDT` bid
   - Reverse legs: `BTC-USDT` ask, `LTC-BTC` ask, `LTC-USDT` bid
2. **Compute net profitability** after the 0.1% fee on each leg:
   - Forward: `capital → LTC → BTC → USDT`, return = `(final − capital) / capital`
   - Reverse: `capital → BTC → LTC → USDT`, same formula
3. **Fire if `return ≥ min_profitability`** — both directions are evaluated independently on every tick.
4. **Execute legs as market orders**, each quantity derived from the previous leg's actual fill (shrunk by the fee), then passed through `adjust_candidate`.

---

## ⚠️ Risk Notes

- **Fee-sensitive** — with 3 legs, the fee drag is ~0.3%, so `min_profitability` below ~0.003% rarely fires in paper.
- **Market orders** — legs execute at the market price; slippage is not modelled in the profit check, only in the final fill.
- **Fixed triangle** — pairs are hard-coded to LTC/BTC/USDT, not configurable.
- Both directions can theoretically fire in the same tick; each is gated independently by profitability.

---

## 📚 Related

- [CrossExchangeArb](CrossExchangeArb.md) — arbitrage *across* two venues instead of within one
- [FundingRateArb](FundingRateArb.md) — arb the funding rate, not the spot spread
- [Strategy index](README.md)
