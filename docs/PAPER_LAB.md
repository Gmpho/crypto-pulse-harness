# 🧪 Crypto Pulse 2026 — Paper Lab

> 🥼 An isolated, zero-risk sandbox to practice trading and hunt for a profitable strategy — without ever touching your real balance.

---

## 🎯 The Problem It Solves

Your live Binance account holds about **$2.77 in dust** (savings `LDUSDT` + tiny leftover positions) — far below Binance spot's **$5.00 minimum order size (`MIN_NOTIONAL`)**. That means:

```mermaid
flowchart LR
    classDef money fill:#fef3c7,stroke:#f59e0b,stroke-width:2px,color:#78350f;
    classDef reject fill:#fee2e2,stroke:#ef4444,stroke-width:2px,color:#7f1d1d;
    classDef warn fill:#fef9c3,stroke:#eab308,stroke-width:2px,color:#713f12;
    classDef ok fill:#dcfce7,stroke:#22c55e,stroke-width:2px,color:#14532d;

    A["💵 Real balance: $2.77"]:::money --> B{Can we place a live order?}:::warn
    B -->|"Order < $5.00"| C["🚫 Rejected by Binance<br/><code>MIN_NOTIONAL</code>"]:::reject
    B -->|"Order ≥ $5.00"| D["⚠️ Would need more capital"]:::warn
    C --> E["🙅 Real trading: impossible"]:::reject
    D --> E
```

So instead of staring at a dormant account, the **Paper Lab** gives the $2.77 a playground:

- 📈 **Paper Account** — a virtual wallet that starts at exactly your real $2.77
- 🔎 **Backtest Hunt** — brute-force three strategies against synthetic *and* live market data
- 🧠 **Hunting Mode** — lets the virtual account trade *below* the $5 floor (the real floor is shown as an awareness badge, not a blocker)
- 🛡️ **Hard Isolation** — the lab physically cannot reach the live trading pipeline, your API keys, or your balance

---

## 🏗️ Architecture: Zero-Touch Isolation

The lab is a **sibling module, not a child** of the live pipeline. It imports **nothing** from `swarm`, `bot`, `binance_server`, or `verifier` — and a pytest AST guard enforces that forever.

```mermaid
flowchart TB
    classDef live fill:#7f1d1d,stroke:#f87171,stroke-width:2px,color:#fecaca;
    classDef lab fill:#3b0764,stroke:#c084fc,stroke-width:2px,color:#f3e8ff;
    classDef data fill:#083344,stroke:#22d3ee,stroke-width:2px,color:#cffafe;
    classDef ui fill:#134e4a,stroke:#2dd4bf,stroke-width:2px,color:#ccfbf1;
    classDef gate fill:#451a03,stroke:#fbbf24,stroke-width:2px,color:#fde68a;

    subgraph Live["⚡ LIVE PIPELINE (untouched)"]
        direction TB
        S["swarm/ — 5-node LangGraph"]:::live
        B["bot.py — sovereign trader"]:::live
        BS["mcp/binance_server.py — signed orders"]:::live
        V["devops/verifier.py — risk checks"]:::live
        S --> B --> BS --> V
    end

    subgraph Lab["🧪 PAPER LAB (isolated sandbox)"]
        direction TB
        PT["lab/paper_trader.py<br/>virtual wallet + JSON snapshot"]:::lab
        RG["lab/registry.py<br/>ma_crossover · macd · rsi"]:::lab
        LR["lab/lab_runner.py<br/>signal → risk gate → paper fill"]:::lab
        API["api/routes/lab.py<br/>/lab/* endpoints"]:::lab
        PT <--> LR
        RG --> LR
        LR --> API
    end

    CG["🦎 CoinGecko MCP<br/>(read-only market data)"]:::data
    UI["🖥️ Astro /lab page + 🌗 theme toggle"]:::ui

    CG --> LR
    API --> UI

    Live -.->|"🚫 never called"| Lab
```

| Aspect | Live Pipeline | Paper Lab |
|---|---|---|
| Orders | Binance spot (real money) | Virtual JSON wallet |
| Min order | `$5.00` enforced | `$0.00` (hunting) |
| Market data | Binance + CoinGecko | CoinGecko only |
| Persistence | Database / vault | `lab_paper_account.json` |
| Auth | API keys + vault | nginx `X-API-Key` on mutating routes |
| Real capital at risk | Yes | **Never** |

---

## 🥼 The Paper Account

### A Run Iteration, Step by Step

```mermaid
sequenceDiagram
    participant U as 🖥️ Frontend (/lab)
    participant A as API (lab/run)
    participant CG as 🦎 CoinGecko MCP
    participant S as Strategy Registry
    participant W as Virtual Wallet

    rect rgb(254, 243, 199)
        U->>A: POST /lab/run (coin, strategy, alloc)
    end
    rect rgb(224, 242, 254)
        A->>CG: fetch_market_snapshot(coin_id)
        CG-->>A: price_usd + 7-day sparkline
        A->>S: evaluate(sparkline_df)
        S-->>A: BUY / SELL / HOLD + confidence
    end
    rect rgb(220, 252, 231)
        alt BUY
            A->>W: size = balance × alloc → paper fill
            W-->>A: receipt (fee deducted)
        else SELL
            A->>W: close held position at market
            W-->>A: receipt (PnL realized)
        else HOLD
            A-->>U: "no entry/exit signal"
        end
    end
    A-->>U: ✅ SUCCESS + fresh portfolio summary
```

### Virtual Wallet Rules

- 💰 **Starting balance**: `$2.77` (matches your real account)
- 💸 **Fee model**: `0.1%` per fill — mirrors Binance spot taker fee
- 🧾 **Persistence**: every fill is written to `lab_paper_account.json` (survives container restarts)
- 🧮 **PnL tracking**: per-position average cost basis + realized/unrealized PnL
- 🚫 **Rejections**: insufficient balance, oversell, or `qty ≤ 0` are rejected with clear reasons — no partial weirdness

### The Live-Floor Awareness Badge

```mermaid
flowchart LR
    classDef real fill:#fee2e2,stroke:#ef4444,stroke-width:2px,color:#7f1d1d;
    classDef lab fill:#dcfce7,stroke:#22c55e,stroke-width:2px,color:#14532d;
    classDef note fill:#eff6ff,stroke:#3b82f6,stroke-width:2px,color:#1e3a8a;

    subgraph RealFloor["🔴 On a REAL Binance account"]
        A["Order < $5.00"]:::real --> B["❌ Rejected by exchange"]:::real
    end
    subgraph LabFloor["🟢 In the Paper Lab (hunting mode)"]
        C["Order < $5.00"]:::lab --> D["✅ Simulated fill"]:::lab
        D --> E["👁️ Banner: 'live floor is $5.00'"]:::note
    end
```

The badge keeps you honest: practice below the floor is fine *for learning*, but a real trade still needs **≥ $5.00 per order** — and realistically **$100+** to be worthwhile.

---

## 📚 Strategy Registry

All three strategies live in `lab/registry.py` and are shared with the backtest endpoint:

| ID | Name | Type |
|---|---|---|
| `ma_crossover` | MA Crossover (7/25) | 🏃 Trend-following |
| `macd` | MACD (12/26/9) | 📉 Momentum |
| `rsi` | RSI (14, 30/70) | 🎢 Mean-reversion |

```mermaid
flowchart LR
    classDef strat fill:#3b0764,stroke:#c084fc,stroke-width:2px,color:#f3e8ff;
    classDef eng fill:#083344,stroke:#22d3ee,stroke-width:2px,color:#cffafe;
    classDef runner fill:#134e4a,stroke:#2dd4bf,stroke-width:2px,color:#ccfbf1;

    subgraph One["🔎 Backtest Hunt"]
        M1["ma_crossover"]:::strat --> E1["BacktestEngine"]:::eng
        M2["macd"]:::strat --> E1
        M3["rsi"]:::strat --> E1
    end
    subgraph Two["🥼 Live Paper Account"]
        M4["ma_crossover"]:::strat --> LR2["LabRunner"]:::runner
        M5["macd"]:::strat --> LR2
        M6["rsi"]:::strat --> LR2
    end
```

---

## 🔎 Backtest Hunt

Hunt for an edge before trusting it with a penny:

- 💲 **Default capital**: `$2.77` (yes, the engine runs at $2.77 — floor relaxed to `$1.00`)
- 🧱 **Data sources**:
  - 🧪 `synthetic` — generated OHLCV (optimistic, great for smoke-testing logic)
  - 🌐 `market` — live CoinGecko OHLC history (honest — real fees, real drawdowns)
- 🎯 **Per-run output**: final value, return %, max drawdown, Sharpe, trade count
- ⚠️ **Min-notional note**: every result warns that sub-$5 backtest trades would not fill on a live account

> 💡 **Pro tip:** synthetic runs usually look great; market runs are the reality check. The first hunt on real BTC data finished **-1.48%** vs **+11.9%** synthetic — trust the market column.

---

## 🌗 Bonus: Light / Dark Theme

The whole frontend got a runtime theme toggle alongside the lab:

- ☀️/🌙 Toggle in the navbar (all pages), persisted in `localStorage` (`crypto-theme`)
- 🚫 **Zero flash** — an inline `<head>` script applies the saved theme before first paint
- 🎨 Tokenized via Tailwind v4 `@theme` → all `crypto-*` colors switch between light (`#F8FAFC`) and dark (`#0F172A`) palettes
- 📱 Works on desktop & mobile nav, no page reload needed

---

## 🔌 API Reference

### Paper Lab

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/lab/status` | — | Account summary, isolation flags, live-floor |
| `GET` | `/api/v1/lab/strategies` | — | List registered strategies |
| `POST` | `/api/v1/lab/run` | `X-API-Key` | Run one iteration (`coin_id`, `strategy_id`, `allocation_pct`) |
| `POST` | `/api/v1/lab/reset` | `X-API-Key` | Reset wallet to `$2.77` |
| `GET` | `/api/v1/lab/history` | `X-API-Key` | Trade history (default 50) |

### Backtest

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/backtest/strategies` | — | List strategies |
| `POST` | `/api/v1/backtest/run` | — | Run backtest (`strategy_id`, `initial_capital ≥ 1`, `days`, `data_source`, `coin_id`) |

### Example: Run a Paper Iteration

```bash
curl -X POST http://localhost/api/v1/lab/run \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_SECRET_KEY" \
  -d '{"coin_id": "bitcoin", "strategy_id": "ma_crossover", "allocation_pct": 0.25}'
```

```json
{
  "status": "SUCCESS",
  "signal": "BUY",
  "confidence": 0.65,
  "price_usd": 62906.0,
  "events": ["ma_crossover: BUY signal (conf 0.65) -> SUCCESS"],
  "usd_balance": 2.06245,
  "total_portfolio_usd": 2.77,
  "live_floor_note": "Live Binance spot rejects orders below $5.00 — hunting mode lets this virtual account trade below the floor for practice."
}
```

---

## 🛡️ Security Invariants

1. **Hard isolation** — `lab/*` modules never import `swarm`, `bot`, `binance_server`, or `verifier` (enforced by an AST-based pytest guard).
2. **Read-only market data** — the lab only talks to CoinGecko; it holds no Binance credentials.
3. **No live keys, ever** — the virtual wallet keeps state in a JSON file, not the encrypted vault.
4. **Auth-gated mutations** — run / reset / history require the nginx-injected `X-API-Key`.
5. **Flag-gated routes** — `/api/v1/lab/*` are only registered when `PAPER_LAB_ENABLED=true`.

---

## 🧪 Testing

The lab ships with its own test suite (`tests/test_lab.py`):

| Coverage | What's verified |
|---|---|
| 💵 Wallet | fills, fees, insufficient-balance & oversell rejection, PnL, reset |
| 💾 Persistence | state survives a new instance |
| 🎯 Runner | allocation sizing, unknown-strategy safety |
| 🌐 API | auth (422 missing key, 401 wrong key), happy paths, reset, history |
| 🔬 Backtest | all 3 strategies @ $2.77, synthetic + market, capital floor |
| 🛡️ Isolation | AST guard — lab never imports the live pipeline |

```bash
.venv/bin/pytest tests/test_lab.py -v
```

---

## 🚀 Quickstart

1. Open **http://localhost/lab** (Docker stack already running)
2. **Backtest Hunt** → pick a strategy → flip **Data** to `market` → **Run Backtest**
3. See a market result you like? Set the same strategy in **Paper Account** → **Run Iteration**
4. Watch balance/PnL, then **Reset** whenever you want a clean `$2.77`

> 🗝️ Everything is practice. No order from the Paper Lab has ever touched a real exchange — and by design, it never can.
