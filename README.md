# Crypto Pulse 2026: Sovereign Agentic AI Trading Engine

An autonomous, self-correcting cryptocurrency trading bot built in Python. Combines **Multi-Agent A2A Swarms (LangGraph)**, **Loop & Context Engineering**, **Model Context Protocol (MCP)** with 4 data providers, **Coinbase x402 Agentic Wallet**, **Multi-Provider LLM Router**, and an **AI DevOps Harness**.
 
## Architecture

```
Layer 7: CLI / Cron / Docker / Modal 
Layer 6: AI DevOps Harness + OpenTelemetry
Layer 5: A2A Swarm (5-Node LangGraph Pipeline)
  ┌─ RegimeFilter → Strategist → RiskManager → x402Payer → BinanceExec ─┐
  │   (pre-trade)  (LLM+scan)  (deterministic) (payment)  (execution)   │
  └──────────────────────────────────────────────────────────────────────┘
Layer 4: MCP Tool Servers (CoinGecko, CoinGlass, Regime, Binance)
Layer 3: Context Engineering + Skill Memory
Layer 2: x402 / Agentic Wallet (coinbase-agentkit)
Layer 1: Multi-Provider LLM (OpenAI primary, Anthropic fallback)
``` 

## Quickstart

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && pip install -e .
```

### Run Swarm (Paper Trading)
```bash
python -m crypto_pulse.cli run --mode paper --symbol BTCUSDT
```

### Multi-Iteration Continuous Mode
```bash
python -m crypto_pulse.cli run --mode paper --continuous 5
```

### Scan Market Intelligence
```bash
python -m crypto_pulse.cli scan
```

### Backtest Strategies
```bash
python -m crypto_pulse.cli backtest --strategy ensemble --days 30 --capital 10000
```

### Start Regime Webhook Server
```bash
python -m crypto_pulse.cli webhook --port 8010
```

### Run Tests
```bash
pytest tests/ -v
```

### Docker Deployment
```bash
docker compose up --build -d
```

## 5-Node Pipeline

| Node | Role | Technology |
|------|------|------------|
| **RegimeFilter** | Pre-trade gate (skip if bear/chop) | Regime API + CoinGlass |
| **Strategist** | Multi-pair scan + LLM proposal | OpenAI GPT-4o / Claude + Ensemble Strategy |
| **RiskManager** | Deterministic risk verification | Pydantic math (max $200, 0.5% slippage) |
| **x402Payer** | Agentic Wallet micropayment | coinbase-agentkit (USDC on Base) |
| **BinanceExec** | Order execution | Binance MCP (write-only vault) |

## Key Security Principles

1. **API keys isolated** in MCP server boundaries — LLM never sees them
2. **Deterministic risk gates** — never trust agent self-reporting
3. **x402 USDC micropayments** — pay for premium data via Agentic Wallet
4. **Multi-provider LLM failover** — if OpenAI fails, falls back to Anthropic


Regime: https://getregime.com/quickstart?ref=a7ff37ab
