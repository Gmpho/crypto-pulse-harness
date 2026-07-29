# Crypto Pulse 2026: Sovereign Agentic AI Trading Engine

An autonomous, self-correcting cryptocurrency trading system and market intelligence platform. Combines **Multi-Agent A2A Swarms (LangGraph)**, **Vector RAG Knowledge**, **DuckDuckGo (`ddgs`) Web Search RAG**, **Model Context Protocol (MCP)** microservices, **Hummingbot Micro-Arbitrage**, **Triangular Arbitrage Strategy**, **Whop Subscription Monetization**, **BYOK Encrypted Key Vault**, and an **Astro v7 + React Frontend**.

---

## Architecture Overview

```
Layer 8: Astro v7 + React Frontend (Nginx, localStorage, Dark Theme)
Layer 7: Whop Payment Gateway (Subscriptions, Webhooks, Membership API)
Layer 6: Hummingbot Micro-Arbitrage Engine (Triangular Arb, V2 Quickstart)
Layer 5: FastAPI REST & SSE Streaming Layer
Layer 4: BYOK AES-256-GCM Encrypted Credential Vault
Layer 3: A2A Trading Swarm (5-Node LangGraph Pipeline)
Layer 2: MCP Server Microservices (CoinGecko, CoinGlass, Regime, Binance)
Layer 1: Multi-Provider LLM Router (Groq, OpenAI, Anthropic, OpenRouter, Ollama)
```

---

## Key Features

1. **Triangular Arbitrage Scanner**: Real-time intra-exchange triangular loop detection using live Binance bookTicker prices — not mock data.

2. **Exchange Connector with Live Validation**: Submit exchange API keys via GUI — validated live against Binance/OKX/Bybit/Hyperliquid before saving.

3. **BYOK AES-256-GCM Encrypted Vault**: Exchange API keys encrypted at rest with per-user AES-256-GCM isolation. Never exposed to LLM prompts.

4. **Persistent Connection Status**: Exchange connection persists across page refresh — live balance display, connection badge, and refresh button.

5. **Whop Subscription Monetization**: Three-tier pricing (Free / $19 Starter / $49 Pro) with Whop webhooks for membership lifecycle. Dev tier override for local testing.

6. **API Secret Key Authentication**: `X-API-Key` header injected by nginx at runtime — protects all POST endpoints (connect, control, run).

7. **Multi-Provider LLM Routing with Auto-Failover**: Primary: **Groq** (`llama-3.3-70b-versatile`). Fallbacks: **OpenAI**, **Anthropic**, **OpenRouter**, **Ollama**.

8. **5-Node Swarm Graph (LangGraph)**: Automated pre-trade gatekeeping via `GetRegime` market intelligence. Deterministic mathematical risk verification.

---

## Quickstart

### 1. Docker Production Deployment

```bash
# Build and launch all 5 containers
docker compose up --build -d

# Verify all services healthy
docker compose ps

# Expected:
# crypto-pulse-api      (Port 8000) — FastAPI backend
# crypto-pulse-frontend (Port 80)   — Astro + Nginx frontend
# crypto-pulse-agent                — Swarm execution agent
# crypto-pulse-ollama   (Port 11434) — Local LLM
# crypto-pulse-hummingbot           — Micro-arbitrage engine
```

### 2. Configure Environment

Copy `.env.example` to `.env` and fill in your API keys:

```env
# Required
API_SECRET_KEY=<generated via: openssl rand -hex 32>
VAULT_MASTER_KEY=<generated via: openssl rand -hex 32>
WHOP_WEBHOOK_SECRET=<from Whop dashboard>

# Multi-Provider LLM Keys
GROQ_API_KEY=gsk_your_groq_api_key_here
OPENAI_API_KEY=sk-proj-your_openai_key_here

# Market Data Keys
REGIME_API_KEY=your_regime_api_key
COINGECKO_API_KEY=your_coingecko_api_key
```

---

## CLI Commands

### Run Trading Swarm (Paper Trading Mode)
```bash
crypto-pulse run --mode paper --symbol BTCUSDT
```

### Market Intelligence Scan
```bash
crypto-pulse scan
```

### Backtest Trading Strategies
```bash
crypto-pulse backtest --strategy ensemble --days 30 --capital 10000
```

---

## Running Tests

```bash
.venv/bin/pytest tests/ -v
```

Frontend type check:
```bash
cd frontend && npx astro check
```

---

## Documentation Index

- 📄 [ARCHITECTURE.md](ARCHITECTURE.md): Full technical architecture, swarm graph topology, Hummingbot arb engine, and data flow.
- 📡 [API_DOCUMENTATION.md](API_DOCUMENTATION.md): Complete API reference — market, arbitrage, whop, bot, and chat endpoints.
- ⚙️ [DEPLOYMENT.md](DEPLOYMENT.md): Docker Compose deployment, environment config, and operations guide.
- 🔬 [RESEARCH_AND_OPERATIONS.md](RESEARCH_AND_OPERATIONS.md): GetRegime, CoinGecko, Binance, and triangular arb research.

---

## Security Invariants

1. **Credential Isolation**: Exchange API keys encrypted via BYOK vault (AES-256-GCM). Never exposed to LLM prompts or logs.
2. **API Key Auth**: All POST endpoints protected by `X-API-Key` header injected server-side by nginx.
3. **Live Key Validation**: Exchange keys pinged against live exchange API before saving — fake keys rejected immediately.
4. **Regime Gatekeeping**: New position entries halt when `GetRegime` status is `BEAR` or `CHOP`.
5. **Out-of-Band Risk Verification**: Trade entries pass non-LLM, deterministic Python math checks (`RiskVerifier`).
