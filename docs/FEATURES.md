# ✨ Crypto Pulse 2026 — Feature Catalogue

> A guided tour of every subsystem in **Crypto Pulse 2026** — what it does, where it lives, and how the pieces fit together.

---

## 🗺️ Feature Map

```mermaid
flowchart TB
    classDef ui fill:#134e4a,stroke:#2dd4bf,stroke-width:2px,color:#ccfbf1;
    classDef api fill:#3b0764,stroke:#c084fc,stroke-width:2px,color:#f3e8ff;
    classDef core fill:#083344,stroke:#22d3ee,stroke-width:2px,color:#cffafe;
    classDef data fill:#7f1d1d,stroke:#f87171,stroke-width:2px,color:#fecaca;
    classDef money fill:#fef3c7,stroke:#f59e0b,stroke-width:2px,color:#78350f;
    classDef llm fill:#052e16,stroke:#4ade80,stroke-width:2px,color:#dcfce7;

    UI["🖥️ Astro + React Frontend<br/>dashboard · charts · lab · theme toggle"]:::ui --> API["⚡ FastAPI REST + SSE"]:::api
    API --> SW["🤖 5-Node A2A Trading Swarm"]:::core
    API --> LAB["🧪 Paper Lab (isolated)"]:::core
    API --> ARB["🔄 Arbitrage Engines"]:::core
    API --> CHAT["💬 AI Assistant (RAG + web)"]:::core

    SW --> MCP["🌐 MCP Servers<br/>GetRegime · CoinGecko · CoinGlass · Binance"]:::data
    LAB --> CG["🦎 CoinGecko (read-only)"]:::data
    ARB --> HB["🤖 Hummingbot"]:::data

    API --> WHOP["💳 Whop Subscriptions"]:::money
    SW --> VAULT["🔐 BYOK AES-256-GCM Vault"]:::llm
    SW --> LLM["🧠 Multi-Provider LLM Router"]:::llm
```

| # | Feature | Docs |
|---|---|---|
| 1 | 🤖 Agentic Trading Swarm (5-node LangGraph) | [ARCHITECTURE.md](../ARCHITECTURE.md) |
| 2 | 🧪 Isolated Paper Lab + Backtest Hunt | [PAPER_LAB.md](PAPER_LAB.md) |
| 3 | 🔄 Triangular / Cross-Exchange / Grid Arbitrage | [ARCHITECTURE.md](../ARCHITECTURE.md) |
| 4 | 📡 Market Intelligence (GetRegime · CoinGecko · CoinGlass) | [RESEARCH_AND_OPERATIONS.md](../RESEARCH_AND_OPERATIONS.md) |
| 5 | 💬 AI Assistant with Dual RAG + Web Search | [API_DOCUMENTATION.md](../API_DOCUMENTATION.md) |
| 6 | 🔐 BYOK Vault + API-Key Auth + Risk Verifier | [ARCHITECTURE.md](../ARCHITECTURE.md) |
| 7 | 💳 Whop Subscription Monetization | [API_DOCUMENTATION.md](../API_DOCUMENTATION.md) |
| 8 | 🧠 Multi-Provider LLM Router with Failover | [ARCHITECTURE.md](../ARCHITECTURE.md) |
| 9 | 🌗 Light/Dark Theme + /lab Frontend | [PAPER_LAB.md](PAPER_LAB.md) |

---

## 1. 🤖 Agentic Trading Swarm

The heart of the platform: a **5-node LangGraph state machine** that gates every trade through market intelligence, an LLM strategist, and deterministic risk math.

```mermaid
flowchart LR
    classDef gate fill:#fef3c7,stroke:#f59e0b,stroke-width:2px,color:#78350f;
    classDef halt fill:#fee2e2,stroke:#ef4444,stroke-width:2px,color:#7f1d1d;
    classDef node fill:#3b0764,stroke:#c084fc,stroke-width:2px,color:#f3e8ff;
    classDef ok fill:#dcfce7,stroke:#22c55e,stroke-width:2px,color:#14532d;

    Start([Start]):::ok --> R1{"1. RegimeFilter<br/>GetRegime.com"}:::gate
    R1 -->|"BEAR / CHOP"| Halt[Halt ⏸️ preserve capital]:::halt
    R1 -->|"BULL"| S2["2. Strategist<br/>LLM + CoinGecko scan"]:::node
    S2 --> R3{"3. RiskManager<br/>deterministic math"}:::gate
    R3 -->|"risk exceeded"| Rej[Reject ❌]:::halt
    R3 -->|"passed"| X4["4. x402Payer<br/>USDC micropayment"]:::node
    X4 --> X5["5. BinanceExec<br/>signed order"]:::node
```

- 🔒 **Regime gatekeeping** — long entries halt during `BEAR` / `CHOP`
- 🧮 **Deterministic `RiskVerifier`** — $200 max order, 0.5% max slippage, 2:1 reward:risk
- 🪙 **x402 micropayments** — Coinbase AgentKit USDC on Base

---

## 2. 🧪 Isolated Paper Lab

Turn your dust balance into a **zero-risk practice arena**. Read the full deep-dive in [PAPER_LAB.md](PAPER_LAB.md).

| Capability | Detail |
|---|---|
| 🥼 Virtual wallet | Starts at `$2.77`, 0.1% fee, JSON persistence |
| 🎯 Hunting mode | Trades below the `$5` Binance floor, with a visible awareness badge |
| 📚 Strategies | MA Crossover · MACD · RSI (shared registry) |
| 🔎 Backtest Hunt | `$2.77` capital, `synthetic` **or** live `market` OHLC |
| 🛡️ Isolation | Never imports `swarm`/`bot`/`binance_server`/`verifier` |

```mermaid
flowchart LR
    classDef hunt fill:#083344,stroke:#22d3ee,stroke-width:2px,color:#cffafe;
    classDef run fill:#3b0764,stroke:#c084fc,stroke-width:2px,color:#f3e8ff;
    classDef reset fill:#052e16,stroke:#4ade80,stroke-width:2px,color:#dcfce7;

    A["🔎 Backtest Hunt<br/>find an edge"]:::hunt --> B["🎯 Run Iteration<br/>practice it"]:::run
    B --> C["🔄 Reset<br/>clean $2.77"]:::reset
    C --> A
```

---

## 3. 🔄 Arbitrage Engines

- 🔁 **Triangular Arbitrage** — real-time Binance `bookTicker` loop detection (no mock data)
- 🌍 **Cross-Exchange Arb** — funding-rate arbitrage across venues
- 📊 **Grid Trader** — automated range-bound grid orders
- All driven by the **Hummingbot** engine via MQTT commands

---

## 4. 📡 Market Intelligence

- **GetRegime** — macro regime (`bull` / `bear` / `chop`) with confidence scoring and webhooks
- **CoinGecko** — live prices, OHLC history, sparklines, 24h volume
- **CoinGlass** — funding rates, open interest, whale moves

---

## 5. 💬 AI Assistant (Dual RAG)

- 🧠 **Vector RAG** — internal SOPs, strategy heuristics, risk rules
- 🌐 **DDGS Web Search RAG** — real-time DuckDuckGo news, off-thread
- ⚡ **Smart small-talk filter** — sub-200ms replies for greetings
- 🖼️ **Chart scan** — vision-capable analysis of uploaded screenshots

---

## 6. 🔐 Security

1. **BYOK AES-256-GCM Vault** — per-user encrypted keys, never in LLM prompts
2. **nginx `X-API-Key` injection** — every mutating POST is protected
3. **Live key validation** — exchange keys pinged before saving
4. **Out-of-band risk verification** — LLM signals always pass deterministic checks

---

## 7. 💳 Whop Subscription Monetization

- 🆓 **Free** / **$19 Starter** / **$49 Pro** tiers
- 🔄 Webhook-driven membership lifecycle (create, renew, cancel, refund)
- 🧪 Dev-tier override for local testing

---

## 8. 🧠 Multi-Provider LLM Router

```mermaid
flowchart LR
    classDef req fill:#fef3c7,stroke:#f59e0b,stroke-width:2px,color:#78350f;
    classDef prim fill:#052e16,stroke:#4ade80,stroke-width:2px,color:#dcfce7;
    classDef fail fill:#3b0764,stroke:#c084fc,stroke-width:2px,color:#f3e8ff;
    classDef local fill:#083344,stroke:#22d3ee,stroke-width:2px,color:#cffafe;

    Req[Request]:::req --> P["🧠 Provider Router"]:::req
    P -->|"primary"| G["Groq llama-3.3-70b"]:::prim
    G -->|"429 / timeout"| O1["OpenAI"]:::fail
    O1 -->|"429 / timeout"| A["Anthropic"]:::fail
    A -->|"429 / timeout"| OR["OpenRouter"]:::fail
    OR -->|"429 / timeout"| OL["Ollama local"]:::local
```

Auto-failover on HTTP 429 rate limits and timeouts, with a `PREFERRED_PROVIDER` override.

---

## 9. 🌗 Frontend Experience

- 🎨 **Glassmorphism UI** — tokenized via Tailwind v4 `@theme`
- 🌙/☀️ **Theme toggle** — persisted in `localStorage`, zero-flash inline script
- 📊 **Charts** — price, equity-curve, and drawdown visualizations
- 🧪 **/lab page** — paper account + backtest hunt in one view

---

## 🧪 Testing

```bash
# Full backend suite (184 tests)
.venv/bin/pytest tests/ -v

# Lab + isolation guard specifically
.venv/bin/pytest tests/test_lab.py -v

# Frontend type check
cd frontend && npx astro check
```

---

## 📚 More Docs

- 📄 [ARCHITECTURE.md](../ARCHITECTURE.md) — system design & swarm topology
- 🧪 [PAPER_LAB.md](PAPER_LAB.md) — the isolated zero-risk sandbox
- 📡 [API_DOCUMENTATION.md](../API_DOCUMENTATION.md) — full REST reference
- ⚙️ [DEPLOYMENT.md](../DEPLOYMENT.md) — Docker Compose & env config
- 🔬 [RESEARCH_AND_OPERATIONS.md](../RESEARCH_AND_OPERATIONS.md) — research & CLI guide
