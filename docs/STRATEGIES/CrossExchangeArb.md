# 🌍 CrossExchangeArb

> Exploits the **price spread for the same pair across two venues**: buy on the cheaper exchange, sell on the more expensive one, both as maker limit orders, only when the spread clears `min_spread`.

**File:** `hummingbot_files/hummingbot_scripts/CrossExchangeArb.py`
**Type:** Arbitrage (cross-exchange)
**Default exchanges:** `binance_paper_trade` (buy) ↔ `kucoin_paper_trade` (sell) · **Default pair:** BTC-USDT

---

## 🎯 What It Does

Compares the **ask** on the buy-side exchange against the **bid** on the sell-side exchange every tick. If the resulting spread meets `min_spread`, it constructs two maker `OrderCandidate`s (buy + sell) and routes them through each exchange's `budget_checker.adjust_candidate` before placing.

---

## ⚙️ Configuration

| Field | Default | Prompt | Meaning |
|---|---|---|---|
| `buy_exchange` | `binance_paper_trade` | Exchange to buy on (lower price) | Venue where the pair is cheaper |
| `sell_exchange` | `kucoin_paper_trade` | Exchange to sell on (higher price) | Venue where the pair is pricier |
| `trading_pair` | `BTC-USDT` | Trading pair | Instrument to arb |
| `min_spread` | `0.002` | Min spread (`0.002` = 0.2%) | Trigger threshold |
| `order_amount` | `0.001` | Order amount in base asset | Size per leg |

---

## ⚙️ How It Works

1. **Price both sides**:
   - Buy price = `get_price_for_volume(buy_exchange, is_buy=True, order_amount)`
   - Sell price = `get_price_for_volume(sell_exchange, is_buy=False, order_amount)`
2. **Compute spread** = `(sell_price − buy_price) / buy_price` and log it every tick.
3. If `spread ≥ min_spread`, build an `OrderCandidate` for each leg (both `is_maker=True`, `LIMIT`).
4. **Adjust both via `budget_checker`** (`all_or_none=False`) so balances/inventory limits are respected.
5. Place the buy and sell if the adjusted amounts are still `> 0`.

---

## ⚠️ Risk Notes

- **Maker only** — both legs rest as limit orders; the sell leg may fill before the buy leg, or never fill (inventory/execution risk).
- **No fee model** — the profit check ignores taker/maker fees; keep `min_spread` comfortably above the combined fee rate.
- Both connectors must be **connected and ready**; a missing connector skips the tick.
- Liquidity depth is not part of the trigger — only the price for the configured `order_amount`.

---

## 📚 Related

- [XAMM](XAMM.md) — same two-venue idea but *continuous* quoting instead of opportunistic arb
- [FundingRateArb](FundingRateArb.md) — arb across spot and perp
- [Strategy index](README.md)
