# Crypto Pulse 2026: GetRegime, CoinGecko & Binance Agentic AI Operations & Research Guide

This document summarizes the technical research, architecture, installation commands, test suites, and CLI operations for **Crypto Pulse 2026** — a sovereign, self-correcting agentic AI trading system combining GetRegime macro intelligence, CoinGecko market data, and Binance order execution vaults.

---

## 🏛️ 1. Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                          AI DevOps & Harness Layer                              │
│   - Financial Risk Gates  - OpenTelemetry Tracing  - Token/Cost Budgeting       │
├─────────────────────────────────────────────────────────────────────────────────┤
│                     A2A Swarm Topology (5-Node LangGraph)                       │
│                                                                                 │
│  [1. RegimeFilter] ──► [2. Strategist] ──► [3. RiskManager] ──► [4. x402Payer]  │
│    (GetRegime.com)      (LLM + CG Scan)    (RiskVerifier)    (Base USDC)    │
│                                                                        │        │
│                                                                        ▼        │
│                                                                [5. BinanceExec] │
│                                                                  (Signed Vault) │
├─────────────────────────────────────────────────────────────────────────────────┤
│                   MCP Data & Execution Infrastructure Layer                     │
│  ┌───────────────────────┬───────────────────────┬───────────────────────────┐  │
│  │ Regime MCP Server     │ CoinGecko MCP Server  │ Binance MCP Exec Vault    │  │
│  │ (getregime.com API)   │ (Read-only Market API)│ (Write-only Signed API)   │  │
│  └───────────────────────┴───────────────────────┴───────────────────────────┘  │
├─────────────────────────────────────────────────────────────────────────────────┤
│                        Agentic Skills & CLI Tools                               │
│  - CoinGecko Agent SKILL (`coingecko/skills`) installed via `npx skills add`    │
│  - CoinGecko CLI (`cg` v1.1.7) installed at `/usr/local/bin/cg`                 │
│  - Binance Skills Hub (`binance-skills-hub` & `binance-web3`) (17 Skills)       │
│  - Binance CLI (`@binance/binance-cli`) for terminal automation                 │
│  - Coinbase x402 Protocol & CDP Agentic Wallet (`coinbase-agentkit`)            │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🌐 2. GetRegime Market Intelligence Research (`https://getregime.com`)

### A. Executive Overview
- **Documentation & Registration**: `https://getregime.com/quickstart?ref=a7ff37ab`
- **Purpose**: GetRegime provides macro cryptocurrency regime classification (`bull`, `bear`, or `chop`) and sentiment indicators specifically built for algorithmic trading bots and autonomous AI agents.
- **Latency**: Sub-200ms REST & Webhook endpoints.

### B. Core Features (`https://getregime.com/#features`)
- **Regime Labels**: `bull` (trending up), `bear` (trending down), `chop` (sideways/high-volatility whip-saws).
- **Confidence Multiplier**: 0.0 to 1.0 confidence score used by `RiskVerifier` to scale position sizes.
- **10-Signal Decomposition**: Combines DXY, SPX, funding rate bias, liquidation imbalance, Fear & Greed index, DeFi TVL, and stablecoin netflows into transparent signal breakdowns (`bullish`, `bearish`, `neutral`).
- **Webhooks**: Real-time HTTP POST alerts on regime shifts (e.g. `bull` → `bear`).

### C. Primary Endpoints & Response Schema
- **Market Regime Endpoint**: `GET https://getregime.com/api/v1/market/regime`
- **Sample Live JSON Response**:
```json
{
    "regime": "bear",
    "confidence": 0.67,
    "classifiedAt": 1784768766637,
    "signalCount": 9,
    "signalSummary": {
        "bullish": 0,
        "bearish": 3,
        "neutral": 6
    },
    "regimeSubtype": "standard",
    "regimeDurationHours": 1191.8,
    "_tier": "free",
    "_delayed": true
}
```

### D. Use Cases (`https://getregime.com/use-cases`)
1. **Pre-Trade Gatekeeping**: Automatically halt long entries during `bear` or `chop` regimes (`RegimeFilter` node).
2. **Dynamic Risk Sizing**: Scale position sizing based on GetRegime confidence score (e.g., 80% confidence = 100% size, 40% confidence = 50% size).
3. **Webhook Signal Ingestion**: Instantly trigger portfolio rebalancing via `crypto-pulse webhook`.

---

## 🦎 3. CoinGecko AI Suite & CLI Research

### A. CoinGecko Agent Skill (`coingecko/skills`)
- **Global Installation Command**:
  ```bash
  npx skills add coingecko/skills -g -y
  ```

### B. CoinGecko MCP Server
- **Public Endpoint**: `https://mcp.api.coingecko.com/mcp`
- **Pro Endpoint**: `https://mcp.pro-api.coingecko.com/mcp`

### C. CoinGecko CLI (`cg` v1.1.7)
- **Binary Location**: `/usr/local/bin/cg`
- **Commands**:
  ```bash
  cg price --ids bitcoin,ethereum,solana -o json
  cg trending -o json
  cg tui markets
  ```

---

## 🟡 4. Binance Ecosystem & CLI Research

### A. Binance Skills Hub (`binance-skills-hub`)
- **Installation Command**:
  ```bash
  npx skills add https://github.com/binance/binance-skills-hub
  ```

### B. Binance CLI (`@binance/binance-cli`)
- **Interactive Run Command**:
  ```bash
  npx -y @binance/binance-cli -i
  ```

### C. Binance Connector Python SDK (`binance-connector`)
- Encapsulated inside `crypto_pulse/mcp/binance_server.py` using `binance.spot.Spot`.

---

## 🚀 5. Crypto Pulse 2026 CLI Commands & Examples

### Package Installation Command
```bash
cd "/home/giftmpho/crypto pulse 2026"
source .venv/bin/activate
pip install -e .
```

### 1. Market Scanner (`crypto-pulse scan`)
Fetches live GetRegime classification, BTC Open Interest, and top coin snapshots:
```bash
crypto-pulse scan
```
**Example Output**:
```
╭─────────── Market Regime (GetRegime.com) ────────────╮
│ Regime: BEAR                                         │
│ Confidence: 0.67%                                    │
│ Action: neutral                                      │
│ Duration: 1191.8h                                    │
│ Signals: 0 bull / 0 bear / 0 neutral                 │
╰──────────────────────────────────────────────────────╯
BTC Open Interest: $15,200,000,000
  BITCOIN      $65,881.00  BEARISH     Vol: $28,232,620,914
  ETHEREUM     $1,928.16  BEARISH     Vol: $10,002,500,528
  SOLANA       $   78.12  BEARISH     Vol: $1,636,484,743
```

### 2. Autonomous Swarm Execution (`crypto-pulse run`)
Runs the 5-node LangGraph agent pipeline:
```bash
crypto-pulse run --symbol BTCUSDT --mode paper
```

### 3. Historical Strategy Backtesting (`crypto-pulse backtest`)
```bash
crypto-pulse backtest --symbol BTCUSDT --days 30 --strategy ensemble
```

### 4. Regime Webhook Receiver Server (`crypto-pulse webhook`)
```bash
crypto-pulse webhook --host 0.0.0.0 --port 8010
```

---

## 🧪 6. Test Suite Verification

Run the full pytest suite (41/41 unit & integration tests passing):

```bash
.venv/bin/pytest tests/ -v
```

**Results**:
```
============ 41 passed, 1 warning in 12.61s ============
```
