# 🕯️ CandleSignal

> A **signal-driven strategy** that reads the order book to synthesize candles and acts when a run of consistently strong bullish or bearish candles appears. Buys on a bullish streak, sells on a bearish streak — cancelling the prior order first.

**File:** `hummingbot_files/hummingbot_scripts/CandleSignal.py`
**Type:** Signal-driven (candle pattern)
**Default exchange:** `binance_paper_trade` · **Default pair:** ETH-USDT

---

## 🎯 What It Does

Synthesizes a candle from the live order book each tick (close = mid-price, open/mid = the order-book mid). It scores how many of the last `lookback_candles` are *strong* bullish vs *strong* bearish candles (body ≥ threshold %), and triggers when one side dominates (~60%+).

---

## ⚙️ Configuration

| Field | Default | Prompt | Meaning |
|---|---|---|---|
| `exchange` | `binance_paper_trade` | Exchange | Venue |
| `trading_pair` | `ETH-USDT` | Trading pair | Instrument |
| `order_amount` | `0.01` | Order amount in base | Order size |
| `lookback_candles` | `5` | Number of candles to analyze | Signal window |
| `bull_threshold` | `0.02` | Bullish candle body min % | Body size for a "strong" bullish candle |
| `bear_threshold` | `0.02` | Bearish candle body min % | Body size for a "strong" bearish candle |

---

## ⚙️ How It Works

1. **Build a candle** per tick:
   - `bid`/`ask` = order-book price for the configured `order_amount` (falls back to the close price if unsupported).
   - `mid` = (bid + ask) / 2, `body_pct` = `|close − mid| / mid × 100`, `bullish` = `close > mid`.
2. Append to a history buffer capped at `2 × lookback_candles`.
3. **Score the window**: count candles that are `bullish && body_pct ≥ bull_threshold`, and `!bullish && body_pct ≥ bear_threshold`.
   - `bullish_count ≥ lookback × 0.6` → `bull`
   - `bearish_count ≥ lookback × 0.6` → `bear`
4. Ignore if the signal is `None` or unchanged since the last order.
5. Cancel active orders on the pair, then place a **LIMIT** buy (bull) or sell (bear) at the current mid.

With defaults, 3 of the last 5 candles must be strong-bodied in the same direction to fire.

---

## ⚠️ Risk Notes

- **Synthetic candles** — these are constructed from live order-book price-for-volume, not true OHLCV bars; they measure the current book, not historical price action.
- **Majority rule** — a 3-of-5 requirement still lets two counter-candles slip in; tune `lookback_candles` up to require a cleaner run.
- One order at a time, re-priced only when the signal flips.

---

## 📚 Related

- [AroonStrategy](AroonStrategy.md) — trend signals from the Aroon indicator instead of candle bodies
- [Strategy index](README.md)
