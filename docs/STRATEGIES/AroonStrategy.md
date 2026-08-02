# 📈 AroonStrategy

> A **trend-following signal strategy** built on the Aroon indicator. It computes Aroon-Up/Aroon-Down over a rolling window and places a single limit order when a strong, fresh trend is detected — buying on an up-trend, selling on a down-trend, cancelling any prior order first.

**File:** `hummingbot_files/hummingbot_scripts/AroonStrategy.py`
**Type:** Signal-driven (trend)
**Default exchange:** `binance_paper_trade` · **Default pair:** ETH-USDT

---

## 🎯 What It Does

Keeps a rolling window of `aroon_period + 1` mid-prices. Each tick it computes how recently the highest (Aroon-Up) and lowest (Aroon-Down) prices occurred within the window and converts them to 0–100 scores. A fresh, decisive trend (one score above `threshold` and dominating the other) triggers a limit order in that direction — but only when the signal **changes** from the last one.

---

## ⚙️ Configuration

| Field | Default | Prompt | Meaning |
|---|---|---|---|
| `exchange` | `binance_paper_trade` | Exchange | Venue |
| `trading_pair` | `ETH-USDT` | Trading pair | Instrument |
| `order_amount` | `0.01` | Order amount in base | Order size |
| `aroon_period` | `14` | Aroon calculation period | Lookback window (bars/ticks) |
| `threshold` | `70` | Signal threshold (0–100) | Score needed to call a trend |

---

## ⚙️ How It Works

1. Append the current mid-price to a rolling list, trimming anything beyond `aroon_period + 1`.
2. Once the window is full, compute:
   - `aroon_up = (period − bars_since_high) / period × 100`
   - `aroon_down = (period − bars_since_low) / period × 100`
3. Signal logic:
   - `aroon_up > threshold` **and** `aroon_up > aroon_down` → `buy`
   - `aroon_down > threshold` **and** `aroon_down > aroon_up` → `sell`
4. Ignore if the signal is unchanged (`None` or same as `_last_signal`).
5. Cancel active orders on the pair, then place a **LIMIT** order at the current price in the signal direction.

A score of 100 means the extreme happened on the *current* bar (freshest trend); 0 means it happened at the far edge of the window.

---

## ⚠️ Risk Notes

- **Chop-averse, trend-thirsty** — a score above 70 requires the extreme to be very recent; sideways markets rarely trigger.
- **One order at a time** — the previous order is cancelled before the new one is placed.
- **Single-bar sample** — the Aroon extreme is based on the exact mid-price samples; a noisy tick can fake a fresh extreme.
- The order rests at the current price and is not re-priced until the signal flips again.

---

## 📚 Related

- [CandleSignal](CandleSignal.md) — a different signal source (candle bodies vs Aroon)
- [Strategy index](README.md)
