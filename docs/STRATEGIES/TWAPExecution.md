# ⏱️ TWAPExecution

> **Time-Weighted Average Price** execution: splits a large order into `slices` equal-sized limit orders fired one per `interval_seconds`, so you enter or exit a position gradually instead of slamming the book.

**File:** `hummingbot_files/hummingbot_scripts/TWAPExecution.py`
**Type:** Execution algorithm
**Default exchange:** `binance_paper_trade` · **Default pair:** ETH-USDT

---

## 🎯 What It Does

Every `interval_seconds`, cancels the previous slice's resting order (if any) and places the next slice of `total_quantity / slices` at the current mid-price. Runs exactly `slices` times, then marks itself `done`.

---

## ⚙️ Configuration

| Field | Default | Prompt | Meaning |
|---|---|---|---|
| `exchange` | `binance_paper_trade` | Exchange | Venue |
| `trading_pair` | `ETH-USDT` | Trading pair | Instrument |
| `side` | `buy` | buy or sell | Direction of the whole program |
| `total_quantity` | `0.1` | Total quantity to execute | Full size to spread out |
| `slices` | `10` | Number of slices | How many pieces |
| `interval_seconds` | `10` | Seconds between slices | Cadence |

With defaults: 10 × `0.01` buy slices, one every 10s → the full `0.1` is targeted over ~100s.

---

## ⚙️ How It Works

1. Each tick:
   - If `_done` → exit forever.
   - If fewer than `interval_seconds` have elapsed since the last slice → wait.
   - If `slice_count ≥ slices` → mark `done`, log "TWAP completed all slices".
2. Otherwise: cancel any resting order on the pair, read the mid-price, and place a **LIMIT** slice of `total_quantity / slices`:
   - `side == "buy"` → buy at mid, else sell at mid.
3. Increment the slice counter, stamp the time, and remember the order id.

---

## ⚠️ Risk Notes

- **Market drift** — each slice quotes the *current* mid, so the fill price follows the market, not a fixed benchmark.
- **One slice rests at a time** — the previous slice is cancelled before the next is placed (no stacking).
- **Time-based, not fill-based** — a slice that fills instantly is still followed by the next slice on schedule.
- Good for reducing market impact and average entry price; bad if you need guaranteed execution speed.

---

## 📚 Related

- [Strategy index](README.md)
