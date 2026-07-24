# Crypto Pulse 2026: Sovereign Agentic AI Trading Engine

An autonomous, self-correcting cryptocurrency trading system and market intelligence platform. Combines **Multi-Agent A2A Swarms (LangGraph)**, **Vector RAG Knowledge**, **DuckDuckGo (`ddgs`) Web Search RAG**, **Model Context Protocol (MCP)** microservices, **Coinbase x402 Agentic Wallet**, **Multi-Provider LLM Router**, and an **Astro v7 + React Frontend** with local chat persistence.

---

## 🏛️ Architecture Overview

```
Layer 7: Astro v7 + React Frontend (Nginx, LocalStorage Persistence, Dark Theme)
Layer 6: FastAPI REST & SSE Streaming Layer (/api/v1/chat, /api/v1/chat/stream)
Layer 5: Vector RAG Engine + DuckDuckGo (ddgs) Live Web Search RAG
Layer 4: A2A Trading Swarm (5-Node LangGraph Pipeline)
  ┌─ RegimeFilter → Strategist → RiskManager → x402Payer → BinanceExec ─┐
  │   (pre-trade)  (LLM+scan)  (deterministic) (payment)  (execution)   │
  └──────────────────────────────────────────────────────────────────────┘
Layer 3: MCP Server Microservices (CoinGecko, CoinGlass, Regime, Binance)
Layer 2: x402 Agentic Micropayments (coinbase-agentkit Base USDC)
Layer 1: Multi-Provider LLM Router (Groq, OpenAI, Anthropic, OpenRouter, Ollama)
```

---

## 🌟 Key Features

1. **Multi-Provider LLM Routing with Auto-Failover**:
   - Primary: **Groq** (`llama-3.3-70b-versatile` - sub-100ms ultra-fast inference)
   - Fallbacks: **OpenAI** (`gpt-4o`), **Anthropic** (`claude-sonnet-4`), **OpenRouter** (`deepseek-r1`), and **Ollama** local/cloud models.
2. **Dual-Layer RAG Engine**:
   - **Vector RAG**: Local domain knowledge & trading SOP retrieval.
   - **Live Web Search RAG**: Real-time news & sentiment snippets via `ddgs` (DuckDuckGo Search) run off-thread with small talk filtering.
3. **8GB RAM Hardware Optimization**:
   - Local Ollama instances constrained to lightweight parameter footprints (`lfm2.5-thinking:1.2b`, `tinyllama`). Heavy reasoning delegated to cloud endpoints (`:cloud`, Groq, OpenRouter).
4. **5-Node Swarm Graph (LangGraph)**:
   - Automated pre-trade gatekeeping via `GetRegime` market intelligence (`bull`, `bear`, `chop`).
   - Non-LLM, deterministic mathematical risk verification (`RiskVerifier`).
5. **Modern Dashboard & UI**:
   - Built with Astro v7, React, and Tailwind CSS.
   - Real-time market metrics, active regime badges, execution history timeline, and persistent chat widget (`localStorage`).

---

## 🚀 Quickstart

### 1. Local Python Environment

```bash
# Create virtual environment and activate
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies in editable mode
pip install -r requirements.txt
pip install -e .
```

### 2. Configure Environment

Copy `.env.example` to `.env` and fill in your API keys:
```bash
cp .env.example .env
```

---

## 💻 CLI Commands

### Run Trading Swarm (Paper Trading Mode)
```bash
crypto-pulse run --mode paper --symbol BTCUSDT
```

### Multi-Iteration Swarm Mode
```bash
crypto-pulse run --mode paper --continuous 5
```

### Market Intelligence Scan
```bash
crypto-pulse scan
```

### Backtest Trading Strategies
```bash
crypto-pulse backtest --strategy ensemble --days 30 --capital 10000
```

### Start Webhook Receiver Server
```bash
crypto-pulse webhook --host 0.0.0.0 --port 8010
```

---

## 🧪 Running Tests

Execute the full pytest suite (66+ unit and integration tests):

```bash
.venv/bin/pytest tests/ -v
```

Frontend type check:
```bash
cd frontend && npx astro check
```

---

## 🐳 Docker Production Deployment

Build and launch all services (API, Frontend, Webhook, Ollama, Agent) with container health checks and isolated bridges:

```bash
docker compose up --build -d
```

View live container status:
```bash
docker compose ps
```

---

## 📚 Documentation Index

- 📄 [ARCHITECTURE.md](file:///home/giftmpho/crypto%20pulse%202026/ARCHITECTURE.md): Full technical architecture, swarm graph topology, and RAG data flow.
- 📡 [API_DOCUMENTATION.md](file:///home/giftmpho/crypto%20pulse%202026/API_DOCUMENTATION.md): Complete OpenAPI specification for FastAPI REST & SSE streaming routes.
- ⚙️ [DEPLOYMENT.md](file:///home/giftmpho/crypto%20pulse%202026/DEPLOYMENT.md): Production Docker Compose deployment, 8GB RAM tuning, and environment setups.
- 🔬 [RESEARCH_AND_OPERATIONS.md](file:///home/giftmpho/crypto%20pulse%202026/RESEARCH_AND_OPERATIONS.md): GetRegime, CoinGecko, and Binance MCP integration guide.

---

## 🛡️ Security & Invariants

1. **Credential Isolation**: Secrets (Binance Keys, CDP Secrets, API Keys) stay strictly inside MCP servers or `.env`. Prompts never contain raw credentials.
2. **Regime Gatekeeping**: New position entries automatically halt when `GetRegime` status is `BEAR` or `CHOP`.
3. **Out-of-Band Risk Verification**: Trade entries must pass non-LLM, deterministic Python math checks (`RiskVerifier`).
