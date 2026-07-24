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
    Start([Start Swarm]) --> RegimeFilter
    
    RegimeFilter{"1. RegimeFilter<br/>(GetRegime.com)"}
    RegimeFilter -->|BEAR / CHOP| Halt[Halt Execution<br/>HALTED_BEAR_REGIME]
    RegimeFilter -->|BULL| Strategist
    
    Strategist["2. Strategist Node<br/>(LLM + CoinGecko Scan)"] --> RiskManager
    
    RiskManager{"3. RiskManager<br/>(Deterministic RiskVerifier)"}
    RiskManager -->|Risk Exceeded / Invalid| Reject[Reject Trade<br/>REJECTED_SLIPPAGE_OR_SIZE]
    RiskManager -->|Passed Math Checks| x402Payer
    
    x402Payer["4. x402Payer<br/>(Agentic Wallet Micropayment)"] --> BinanceExec
    
    BinanceExec["5. BinanceExec<br/>(Order Execution Vault)"] --> EndReceipt([Execution Receipt])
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
