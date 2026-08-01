# Crypto Pulse 2026: Deployment & Operations Guide

Production setup, Docker Compose deployment, 8GB RAM local/cloud model tuning, and environment configuration guide.

---

## 💻 1. Prerequisites & Environment Configuration

### Required Software
- **Python**: `3.11` or `3.12`
- **Docker**: `Docker Engine 24.0+` & `Docker Compose v2+`
- **Node.js**: `v20` or `v24` (for frontend building)

### Environment Variables (`.env`)
Create a `.env` file from `.env.example`:

```env
# Multi-Provider LLM Keys
GROQ_API_KEY=gsk_your_groq_api_key_here
OPENAI_API_KEY=sk-proj-your_openai_key_here
ANTHROPIC_API_KEY=sk-ant-your_anthropic_key_here
OPENROUTER_API_KEY=sk-or-v1-your_openrouter_key_here
OLLAMA_BASE_URL=http://localhost:11434

# Provider Priority Choice ("auto", "groq", "ollama", "openrouter", "openai")
PREFERRED_PROVIDER=auto

# Regime & Market Data Keys
REGIME_API_KEY=your_regime_api_key
COINGECKO_API_KEY=your_coingecko_api_key
COINGLASS_API_KEY=your_coinglass_api_key

# Binance Credentials (Paper / Live)
BINANCE_API_KEY=your_binance_key
BINANCE_API_SECRET=your_binance_secret
BINANCE_TESTNET=true

# 🧪 Paper Lab (isolated sandbox)
PAPER_LAB_ENABLED=true
PAPER_STARTING_BALANCE_USD=2.77
PAPER_FEE_PCT=0.001
PAPER_MIN_NOTIONAL_USD=5.0
PAPER_LAB_STATE_FILE=lab_paper_account.json
```

> 🧪 The Paper Lab is **on by default** and fully isolated — it never touches your exchange keys, vault, or live pipeline. Set `PAPER_LAB_ENABLED=false` to disable its routes entirely.

---

## 🧠 2. 8GB RAM Hardware Budget & Model Tuning Rules

To prevent host memory swapping or Docker container OOM kills on **8GB RAM** hardware:

1. **Local Model Footprint Limits**:
   - Limit local host Ollama models to **<= 3B parameters** (e.g. `lfm2.5-thinking:1.2b`, `tinyllama`).
   - Memory footprint: ~600MB to 1.2GB RAM.
2. **Cloud Model Offloading**:
   - Route heavy reasoning queries (31B+ models) through cloud-routed providers (`deepseek-v4-flash:cloud`, `gemma4:31b-cloud`, `kimi-k2.7-code:cloud`, Groq, OpenRouter).
   - Memory footprint: **0 MB local RAM**.

---

## 🐳 3. Docker Compose Production Deployment

The production deployment uses multi-stage builds and isolated bridge networks (`frontend-net`, `backend-net`, `mcp-net`).

### Launch Stack
```bash
docker compose up --build -d
```

### Inspect Running Stack
```bash
docker compose ps
```

**Expected Containers**:
- `crypto-pulse-frontend` (Port 80) — Nginx serving built Astro SPA.
- `crypto-pulse-api` (Port 8000) — FastAPI REST & SSE backend.
- `crypto-pulse-agent` — Swarm execution agent.
- `crypto-pulse-ollama` (Port 11434) — Local Ollama LLM container.
- `mcp-regime`, `mcp-binance`, `mcp-coingecko`, `mcp-coinglass` — MCP data microservices.

### View Logs
```bash
# View all logs
docker compose logs -f

# View API logs only
docker logs crypto-pulse-api -f --tail 50
```

---

## 🧪 4. Post-Deployment Verification

### API Health Check
```bash
curl http://localhost:8000/health
```

### Test Chat Endpoint with DDGS Web RAG
```bash
curl -X POST http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What is the latest news for Bitcoin?", "enable_web_search": true}'
```

### Open Dashboard in Browser
Navigate to `http://localhost/dashboard` or `http://localhost/` in your web browser!

### Open the Paper Lab
Navigate to **http://localhost/lab** — practice on the virtual $2.77 account, run the backtest hunt, and toggle the 🌗 light/dark theme.

> 📖 Full guide: [`docs/PAPER_LAB.md`](docs/PAPER_LAB.md)
