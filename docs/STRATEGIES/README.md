# 📊 Crypto Pulse 2026 — Hummingbot Strategy Docs

> One document per trading strategy shipped in `hummingbot_files/hummingbot_scripts/`. Each covers what the strategy does, when to use it, every config field, the exact logic, and the risks.

All strategies extend `StrategyV2Base` and are launched from the frontend **Arbitrage** page, which issues MQTT commands to the Hummingbot engine. Each exposes a pydantic `*Config` class — the fields in the tables below are exactly what the UI prompts for.

---

## 🧭 Strategy Map

```mermaid
flowchart TB
    classDef arb fill:#7f1d1d,stroke:#f87171,stroke-width:2px,color:#fecaca;
    classDef mm fill:#083344,stroke:#22d3ee,stroke-width:2px,color:#cffafe;
    classDef sig fill:#3b0764,stroke:#c084fc,stroke-width:2px,color:#f3e8ff;
    classDef exec fill:#052e16,stroke:#4ade80,stroke-width:2px,color:#dcfce7;

    A["🔁 Arbitrage<br/>· SmallBudgetTriangularArb<br/>· CrossExchangeArb<br/>· XAMM<br/>· FundingRateArb"]:::arb
    B["📚 Market Making / Grid<br/>· GridTrader<br/>· CLOBMarketMaking<br/>· DataDrivenDMan"]:::mm
    C["📈 Signal-Driven<br/>· AroonStrategy<br/>· CandleSignal"]:::sig
    D["⏱️ Execution<br/>· TWAPExecution"]:::exec
```

| Strategy | Type | Pairs | Exchanges |
|---|---|---|---|
| [SmallBudgetTriangularArb](SmallBudgetTriangularArb.md) | Triangular arb | LTC ↔ BTC ↔ USDT | 1 |
| [CrossExchangeArb](CrossExchangeArb.md) | Cross-exchange arb | Any (default BTC-USDT) | 2 |
| [XAMM](XAMM.md) | Cross-exchange market making | Any (default ETH-USDT) | 2 |
| [FundingRateArb](FundingRateArb.md) | Funding-rate arb | Any (default BTC-USDT) | 2 (spot + perp) |
| [GridTrader](GridTrader.md) | Range-bound grid | Any (default ETH-USDT) | 1 |
| [CLOBMarketMaking](CLOBMarketMaking.md) | Layered market making | Any (default ETH-USDT) | 1 |
| [DataDrivenDMan](DataDrivenDMan.md) | Order-book-aware DMan | Any (default ETH-USDT) | 1 |
| [AroonStrategy](AroonStrategy.md) | Trend signal | Any (default ETH-USDT) | 1 |
| [CandleSignal](CandleSignal.md) | Candle-pattern signal | Any (default ETH-USDT) | 1 |
| [TWAPExecution](TWAPExecution.md) | Time-sliced execution | Any (default ETH-USDT) | 1 |

---

## 🗺️ Where Things Live

```
hummingbot_files/hummingbot_scripts/   → the 10 strategy .py files
hummingbot_files/hummingbot_conf/connectors/  → exchange API-key vault
frontend/src/pages/arbitrage.astro     → strategy launch UI
crypto_pulse/mqtt/client.py            → MQTT command bridge to Hummingbot
```

---

## ⚠️ General Notes

- Every strategy defaults to `binance_paper_trade` (paper trading) — safe to launch without real keys.
- **FundingRateArb** additionally requires a real perpetual connector (`binance_perpetual`); it cannot start without perp API keys (by design).
- Cross-exchange strategies default to `binance_paper_trade` ↔ `kucoin_paper_trade`, both paper connectors.
- All amounts are in the **base asset** unless the field says otherwise.
- Spreads and rates are given as **decimal fractions** (`0.01` = 1%) unless noted.
