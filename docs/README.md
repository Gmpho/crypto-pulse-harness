# 📚 Crypto Pulse 2026 — Documentation Hub

> The complete knowledge base for **Crypto Pulse 2026**: architecture, features, APIs, deployment, and research.

```mermaid
flowchart LR
    classDef home fill:#7f1d1d,stroke:#f87171,stroke-width:2px,color:#fecaca;
    classDef doc fill:#083344,stroke:#22d3ee,stroke-width:2px,color:#cffafe;

    Home["📚 Docs Home"]:::home --> A["📄 Architecture"]:::doc
    Home --> F["✨ Features"]:::doc
    Home --> P["🧪 Paper Lab"]:::doc
    Home --> API["📡 API Reference"]:::doc
    Home --> D["⚙️ Deployment"]:::doc
    Home --> R["🔬 Research & Ops"]:::doc
```

---

## 📖 Index

| Doc | What you'll find |
|---|---|
| 📄 [ARCHITECTURE.md](../ARCHITECTURE.md) | System topology, 5-node swarm graph, MCP infrastructure, security invariants |
| ✨ [FEATURES.md](FEATURES.md) | Complete feature catalogue with diagrams |
| 🧪 [PAPER_LAB.md](PAPER_LAB.md) | Isolated $2.77 sandbox, hunting mode, backtest hunt, theme toggle |
| 📡 [API_DOCUMENTATION.md](../API_DOCUMENTATION.md) | All REST & SSE endpoints with request/response examples |
| ⚙️ [DEPLOYMENT.md](../DEPLOYMENT.md) | Docker Compose, env config, 8GB RAM tuning, verification |
| 🔬 [RESEARCH_AND_OPERATIONS.md](../RESEARCH_AND_OPERATIONS.md) | GetRegime / CoinGecko / Binance research, CLI commands |
| 🔄 [REDIS_EVENT_STREAM.md](REDIS_EVENT_STREAM.md) | Redis-backed event streaming internals |
| 📐 [CRYPTOPULSE_SPECIFICATION.md](CRYPTOPULSE_SPECIFICATION.md) | Full platform specification |
| 📊 [STRATEGIES/](STRATEGIES/README.md) | All 10 Hummingbot trading strategies, documented |

---

## 🗺️ Where Things Live

```
crypto_pulse/
├── api/            → FastAPI routes (market, chat, lab, backtest, whop, system)
├── swarm/          → 5-node LangGraph trading swarm (live pipeline)
├── bot.py          → sovereign trading bot (live pipeline)
├── lab/            → 🧪 isolated Paper Lab (paper_trader, registry, lab_runner)
├── strategies/     → MA crossover, MACD, RSI, ensemble strategy implementations
├── backtest/       → BacktestEngine (synthetic + market OHLC)
├── mcp/            → CoinGecko, CoinGlass, GetRegime, Binance MCP servers
├── llm/            → multi-provider router with auto-failover
├── rag/            → vector RAG engine
└── devops/         → risk verifier, audit, observability

frontend/
├── src/pages/      → dashboard, charts, strategies, arbitrage, assistant, lab
└── src/components/ → widgets, layouts (Navbar, ThemeToggle)
```

---

## 🚀 Quick Links

- Run everything: `docker compose up --build -d`
- Open the app: **http://localhost**
- Open the Paper Lab: **http://localhost/lab**
- Run tests: `.venv/bin/pytest tests/ -v`
