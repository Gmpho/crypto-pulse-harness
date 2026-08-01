# Crypto Pulse 2026: Architecture & System Design

This document details the architectural layout, multi-tier data pipeline, RAG engines, swarm topology, and security invariants of **Crypto Pulse 2026**.

---

## 🏗️ System Architecture Topology

```
┌────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                    Layer 7: User Interface (Frontend)                                  │
│  - Astro v7 + React Dashboard (Nginx container on port 80)                                             │
│  - Real-time Market Metrics, Regime Status Badges, Strategy Execution Receipts Timeline                 │
│  - AI Assistant Widget with localStorage Persistence & Chat Reset Button                               │
│  - 🌗 Light/Dark Theme Toggle (localStorage `crypto-theme`, zero-flash inline script)                   │
│  - 🧪 `/lab` Paper Lab page (isolated sandbox, hunting mode, backtest hunt)                            │
├────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│                                  Layer 6: FastAPI REST & SSE Streaming API                             │
│  - POST /api/v1/chat (Conversational AI with Vector RAG + DDGS Web Search RAG + Multi-Turn History)     │
│  - GET /api/v1/chat/stream (Server-Sent Events streaming token delivery)                              │
│  - GET /api/v1/market/prices, GET /api/v1/market/regime, GET /api/v1/executions                       │
├────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│                                Layer 5: Dual RAG & Intelligence Providers                              │
│  ┌──────────────────────────────────────────────────┬──────────────────────────────────────────────┐   │
│  │ 1. Vector RAG Engine (rag_engine)                │ 2. Web Search RAG Provider (web_search.py)   │   │
│  │    - Domain SOPs & Trading Guidelines            │    - Off-Thread DDGS (DuckDuckGo Search)     │   │
│  │    - Semantic Context Ingestion                  │    - Smart Small-Talk Query Filter           │   │
│  └──────────────────────────────────────────────────┴──────────────────────────────────────────────┘   │
├────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│                             Layer 4: A2A Swarm Topology (5-Node LangGraph)                             │
│                                                                                                        │
│  [1. RegimeFilter] ──► [2. Strategist] ──► [3. RiskManager] ──► [4. x402Payer] ──► [5. BinanceExec]    │
│    (GetRegime.com)      (LLM + CG Scan)    (RiskVerifier)    (Base USDC)        (Signed Vault)    │
├────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│                                    Layer 3: MCP Infrastructure Layer                                   │
│  ┌───────────────────────┬───────────────────────┬───────────────────────┬──────────────────────────┐  │
│  │ Regime MCP Server     │ CoinGecko MCP Server  │ CoinGlass MCP Server  │ Binance MCP Vault        │  │
│  │ (getregime.com API)   │ (Read-only Market API)│ (Funding & OI Data)   │ (Write-only Signed API)  │  │
│  └───────────────────────┴───────────────────────┴───────────────────────┴──────────────────────────┘  │
├────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│                               Layer 2: x402 Protocol & Agentic Wallet                                  │
│  - Coinbase AgentKit (`coinbase-agentkit`) for Base USDC Micropayments & Premium Data Subscriptions    │
├────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│                               Layer 1: Multi-Provider LLM Router                                       │
│  - Groq (llama-3.3-70b) → OpenAI (gpt-4o) → Anthropic (claude-sonnet) → OpenRouter → Ollama Local/Cloud│
└────────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## ⚡ 5-Node A2A Swarm Topology

The autonomous trading swarm is structured as a **5-Node LangGraph State Graph** (`crypto_pulse/swarm/graph.py`):

```mermaid
flowchart LR
    classDef ok fill:#dcfce7,stroke:#22c55e,stroke-width:2px,color:#14532d;
    classDef gate fill:#fef3c7,stroke:#f59e0b,stroke-width:2px,color:#78350f;
    classDef halt fill:#fee2e2,stroke:#ef4444,stroke-width:2px,color:#7f1d1d;
    classDef node fill:#3b0764,stroke:#c084fc,stroke-width:2px,color:#f3e8ff;

    Start([Start Swarm]):::ok --> RegimeFilter

    RegimeFilter{"1. RegimeFilter<br/>(GetRegime.com)"}:::gate
    RegimeFilter -->|BEAR / CHOP| Halt[Halt Execution<br/>HALTED_BEAR_REGIME]:::halt
    RegimeFilter -->|BULL| Strategist

    Strategist["2. Strategist Node<br/>(LLM + CoinGecko Scan)"]:::node --> RiskManager

    RiskManager{"3. RiskManager<br/>(Deterministic RiskVerifier)"}:::gate
    RiskManager -->|Risk Exceeded / Invalid| Reject[Reject Trade<br/>REJECTED_SLIPPAGE_OR_SIZE]:::halt
    RiskManager -->|Passed Math Checks| x402Payer

    x402Payer["4. x402Payer<br/>(Agentic Wallet Micropayment)"]:::node --> BinanceExec

    BinanceExec["5. BinanceExec<br/>(Order Execution Vault)"]:::node --> EndReceipt([Execution Receipt]):::ok
```

### Swarm Node Breakdown

1. **`RegimeFilter` Node**:
   - Queries `RegimeMCPServer` (`https://getregime.com/api/v1/market/regime`).
   - If the market is in `BEAR` or `CHOP` regime, the swarm immediately halts trading to preserve capital.
2. **`Strategist` Node**:
   - Queries `CoinGeckoMCPServer` for multi-pair market snapshots (BTC, ETH, SOL).
   - Generates trade signal proposals using technical indicators (RSI, Moving Averages).
3. **`RiskManager` Node**:
   - Runs deterministic, non-LLM Python verification via `RiskVerifier`.
   - Enforces strict constraints: Max $200 capital per order, max 0.5% slippage, mandatory 2:1 Reward-to-Risk ratio.
4. **`x402Payer` Node**:
   - Leverages `coinbase-agentkit` to process on-chain USDC micropayments on Base network.
5. **`BinanceExec` Node**:
   - Signs and executes spot market orders against the Binance API via write-isolated MCP vault.

---

## 🧪 Paper Lab Architecture (Isolated Sandbox)

The **Paper Lab** (`crypto_pulse/lab/`) is a zero-risk sibling to the live trading swarm. It exists because the real account holds ~$2.77 of dust — below Binance's `$5.00` order floor — so no live trade can fill. Instead of idling, the lab lets that balance *practice*.

**Hard isolation rule:** `lab/*` imports **nothing** from `swarm`, `bot`, `binance_server`, or `verifier`. An AST-based pytest guard (`tests/test_lab.py`) enforces this on every run.

```mermaid
flowchart TB
    classDef live fill:#7f1d1d,stroke:#f87171,stroke-width:2px,color:#fecaca;
    classDef lab fill:#3b0764,stroke:#c084fc,stroke-width:2px,color:#f3e8ff;
    classDef data fill:#083344,stroke:#22d3ee,stroke-width:2px,color:#cffafe;
    classDef api fill:#134e4a,stroke:#2dd4bf,stroke-width:2px,color:#ccfbf1;

    subgraph Live["⚡ LIVE PIPELINE — byte-for-byte untouched"]
        S["swarm/ (5-node LangGraph)"]
        B["bot.py"]
        BS["mcp/binance_server.py"]
        V["devops/verifier.py"]
        S --> B --> BS --> V
    end
    class S,B,BS,V live

    subgraph Lab["🧪 PAPER LAB — isolated"]
        PT["lab/paper_trader.py<br/>virtual wallet → JSON snapshot"]
        RG["lab/registry.py<br/>ma_crossover · macd · rsi"]
        LR["lab/lab_runner.py<br/>signal → risk gate → paper fill"]
        PT <--> LR
        RG --> LR
    end
    class PT,RG,LR lab

    CG["🦎 CoinGecko MCP (read-only)"]:::data
    API["api/routes/lab.py (flag-gated)"]:::api
    BT["api/routes/backtest.py (synthetic + market)"]:::api

    CG --> LR
    LR --> API
    CG --> BT

    Live -.->|"🚫 never called"| Lab
```

### Module Map

| Module | Responsibility |
|---|---|
| `lab/paper_trader.py` | `LabPaperTrader` — virtual $2.77 wallet, 0.1% fees, cost-basis PnL, JSON persistence |
| `lab/registry.py` | `MaCrossoverStrategy` + `STRATEGY_FACTORIES` (`ma_crossover`, `macd`, `rsi`) + `STRATEGY_META` |
| `lab/lab_runner.py` | `LabRunner.run_iteration` — CoinGecko snapshot → sparkline DataFrame → strategy signal → sized paper fill |
| `api/routes/lab.py` | `/lab/status`, `/lab/strategies`, `/lab/run`, `/lab/reset`, `/lab/history` |
| `api/routes/backtest.py` | Backtest at `initial_capital ≥ $1`, `data_source ∈ {synthetic, market}`, min-notional note |

### Hunting Mode & The Live Floor

- 🎯 **Hunting mode** disables min-order enforcement so a $2.77 virtual account can actually trade.
- 👁️ The real Binance floor (`$5.00`) is surfaced as an awareness badge + API note — never a silent surprise.
- 💾 Every fill persists to `lab_paper_account.json`; the account survives container restarts.
- 🔎 **Backtest Hunt** lets you A/B synthetic OHLCV vs live CoinGecko market history at $2.77 before trusting any strategy.

> 🚀 Deeper dive, sequence diagrams, API examples, and the frontend theme toggle → [docs/PAPER_LAB.md](docs/PAPER_LAB.md)

---

## 🧠 Dual RAG & Multi-Provider LLM Router

### 1. Dual RAG Pipeline
- **Vector RAG Engine** (`crypto_pulse/rag/vector_rag.py`): Stores internal SOPs, strategy heuristics, and trading risk rules.
- **DDGS Web Search RAG** (`crypto_pulse/mcp/web_search.py`): Performs real-time DuckDuckGo news retrieval off-thread using `asyncio.to_thread`.
- **Smart Small-Talk Filter**: Skips web search for conversational greetings (`"hello"`, `"thanks"`, `"cool"`), guaranteeing sub-200ms latency for small talk while maintaining deep RAG for news queries.

### 2. Multi-Provider Failover Router (`crypto_pulse/llm/router.py`)
```
Groq (llama-3.3-70b) ──► OpenAI (gpt-4o) ──► Anthropic (claude-sonnet) ──► OpenRouter ──► Ollama (Local/Cloud)
```
- Automatically catches HTTP 429 rate-limit errors or timeouts and falls over to the next available provider.

---

## 🔒 Security Invariants

1. **Credential Isolation**: Secrets (Binance API Keys, CDP Keys, CoinGecko Keys) stay inside MCP servers or `.env`. LLM prompts NEVER see raw API keys.
2. **Out-of-Band Risk Verification**: Trade signals generated by LLMs MUST pass through deterministic Python math checks before execution.
3. **Container Masking**: All keys, `.env`, and `logs/` directory paths are strictly ignored in `.gitignore` and `.dockerignore`.
4. **Paper Lab Isolation**: `lab/*` never imports the live pipeline (`swarm`/`bot`/`binance_server`/`verifier`), holds no exchange credentials, and is only registered behind `PAPER_LAB_ENABLED=true`.
