# CryptoPulse AI 2026 — Architecture & Feature Specification

> **Status:** v0.2.0 — Production-grade autonomous AI crypto trading platform.
> Features are tagged `[IMPLEMENTED]` or `[PLANNED]` throughout.

---

## Table of Contents

1. [System Vision & Core Objectives](#1-system-vision--core-objectives)
2. [Infrastructure & Deployed Architecture](#2-infrastructure--deployed-architecture)
3. [Agentic AI Stack](#3-agentic-ai-stack)
4. [Production Risk & Safety Stack](#4-production-risk--safety-stack)
5. [Strategy Portfolio](#5-strategy-portfolio)
6. [Enterprise Features — Planned Modules](#6-enterprise-features--planned-modules)
7. [Event-Driven Architecture — Redis 8.x](#7-event-driven-architecture--redis-8x)
8. [Dashboard & UI Feature Map](#8-dashboard--ui-feature-map)
9. [Subscription Entitlements Matrix](#9-subscription-entitlements-matrix)
10. [Implementation Roadmap](#10-implementation-roadmap)
11. [Verification & Testing](#11-verification--testing)

---

## 1. System Vision & Core Objectives

**CryptoPulse AI 2026** is an institutional-grade, multi-agent algorithmic trading intelligence and execution platform. It decouples high-level AI reasoning — a 5-node LangGraph agent swarm, an LLM router with 5-provider failover, and a grid of 6 Model Context Protocol (MCP) servers — from deterministic low-latency execution via Hummingbot V2 controllers and a Redis event-stream backbone.

### Core Design Principles

| Principle | Implementation |
|---|---|
| **AI reasoning is non-blocking** | The LLM swarm proposes trades; it does not execute them directly. Execution is delegated to deterministic Hummingbot V2 controllers. |
| **Every trade passes a risk gate** | A `RiskVerifier` circuit breaker — zero LLM involvement — checks slippage, capital caps, balance sufficiency, and regime stance before any order reaches an exchange API. |
| **Credentials never touch LLM context** | API keys are stored AES-256-GCM encrypted in a multi-tenant BYOK vault and decrypted in-memory only inside isolated execution containers. |
| **All decisions are auditable** | Every swarm step, LLM prompt, risk verdict, and fill is logged with structured telemetry via OpenTelemetry + an append-ready audit ledger. |
| **Zero-trust MCP governance** | Each MCP server (CoinGecko, Binance, Regime, etc.) is scoped to read-only market data or write-only execution, never both. |

---

## 2. Infrastructure & Deployed Architecture

### 2.1 Docker Container Topology

```
┌─────────────────────────────────────────────────────────────────────┐
│                        HOST (Ubuntu VPS)                           │
│                                                                     │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────────────┐  │
│  │  frontend    │    │     api      │    │       agent          │  │
│  │  (nginx)     │───▶│  (FastAPI)   │    │  (5-Node Swarm)     │  │
│  │  :80 / :443  │    │  :8000       │    │                      │  │
│  └──────┬───────┘    └──────┬───────┘    └──────────┬───────────┘  │
│         │                   │                        │              │
│         │            ┌──────┴───────┐    ┌──────────┴───────────┐  │
│         │            │   mosquitto  │    │       ollama         │  │
│         │            │   (MQTT)     │    │   (local LLM)       │  │
│         │            │   :1883      │    │   :11434             │  │
│         │            └──────┬───────┘    └──────────────────────┘  │
│         │                   │                                       │
│         │            ┌──────┴───────┐                              │
│         └────────────│  hummingbot  │                              │
│                      │  (execution) │                              │
│                      └──────────────┘                              │
└─────────────────────────────────────────────────────────────────────┘
```

### 2.2 Service Definitions `[IMPLEMENTED]`

| Service | Image | Ports | Networks | Health Check |
|---|---|---|---|---|
| `api` | `Dockerfile.api` (python:3.12-slim) | `8000` | frontend-net, backend-net, mcp-net | `GET /health` |
| `frontend` | `Dockerfile.frontend` (nginx:alpine) | `80`, `443` | frontend-net, backend-net | depends on api |
| `agent` | `Dockerfile` (python:3.12-slim) | — | backend-net, mcp-net | depends on api |
| `ollama` | `ollama/ollama:latest` | `11434` | backend-net | — |
| `mosquitto` | `eclipse-mosquitto:2` | `1883` | backend-net | — |
| `hummingbot` | `hummingbot/hummingbot:latest` | — | backend-net | depends on api + mosquitto |

### 2.3 Network Isolation `[IMPLEMENTED]`

| Network | Type | Services | Exposure |
|---|---|---|---|
| `frontend-net` | bridge | frontend, api | Ingress: 80/443 only |
| `backend-net` | bridge | api, agent, ollama, mosquitto, hummingbot | Internal only |
| `mcp-net` | bridge (internal) | api, agent | No external route |

### 2.4 SSL Termination `[IMPLEMENTED]`

Native HTTPS/WSS termination via Nginx reverse proxy + Let's Encrypt (Certbot):

- **Port 80:** ACME challenge tokens + 301 redirect to HTTPS
- **Port 443:** SSL termination with TLS 1.2/1.3, API proxy with `X-API-Key` injection, WebSocket upgrade path (`/api/v1/stream`) with 86400s timeout, static Astro asset serving
- **Renewal:** Twice-daily cron (`certbot_renew.sh`) with zero-downtime nginx reload
- **Reference:** `deploy/DOCS_SSL_DEPLOYMENT.md`, `deploy/nginx.ssl.conf`, `deploy/certbot_renew.sh`

### 2.5 Volume Mounts `[IMPLEMENTED]`

| Host Path | Container Path | Service | Purpose |
|---|---|---|---|
| `./logs` | `/app/logs` | api, agent | Application logs |
| `./hummingbot_files/hummingbot_conf` | `/home/hummingbot/conf` | hummingbot | Connector YAMLs, global configs |
| `./hummingbot_files/hummingbot_logs` | `/home/hummingbot/logs` | hummingbot | Execution logs |
| `./hummingbot_files/hummingbot_scripts` | `/home/hummingbot/scripts` | hummingbot, api | V2 strategy scripts |
| `./mosquitto/config/mosquitto.conf` | `/mosquitto/config/mosquitto.conf` | mosquitto | MQTT broker config |
| `./deploy/nginx.ssl.conf` | `/etc/nginx/conf.d/default.conf` | frontend | SSL nginx config |

---

## 3. Agentic AI Stack

### 3.1 5-Node LangGraph Swarm `[IMPLEMENTED]`

The swarm is a compiled `StateGraph(BotState)` with five sequential nodes. Any node can short-circuit to `END` via `is_complete` or `kill_switched` flags.

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│  RegimeFilter │────▶│  Strategist  │────▶│ RiskManager  │
│  (Node 1)    │     │  (Node 2)    │     │  (Node 3)    │
└──────────────┘     └──────────────┘     └──────┬───────┘
                                                  │
                                                  ▼
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│ BinanceExec  │◀────│  x402Payer   │◀────│  (approved)  │
│  (Node 5)    │     │  (Node 4)    │     │              │
└──────────────┘     └──────────────┘     └──────────────┘
```

| Node | File | Responsibility |
|---|---|---|
| **RegimeFilter** | `swarm/agents.py` | Fetches market regime from `RegimeMCPServer`. Halts on `bear`, downsizes on `chop`. Also fetches funding rates, open interest, liquidation bias. |
| **Strategist** | `swarm/agents.py` | Scans top-10 coins via `CoinGeckoMCPServer`. Runs each through `EnsembleStrategy` (RSI+MACD). Selects highest-confidence candidate. Invokes `LLMRouter` for natural-language trade proposal. |
| **RiskManager** | `swarm/agents.py` | Routes to `RiskVerifier.verify_proposal()` for standard trades or `verify_triangular_arbitrage_risk()` for triangular arb. Returns adjusted params or rejection. |
| **x402Payer** | `swarm/agents.py` | Processes a random micropayment ($0.001–$0.01 USDC) via `X402PaymentClient` on Base network. |
| **BinanceExec** | `swarm/agents.py` | Executes the trade on Binance (spot or triangular loop) using `risk_adjusted_params`. Returns order ID, fill price, execution receipt. |

### 3.2 BotState Schema `[IMPLEMENTED]`

Defined in `swarm/state.py` (`BotState` Pydantic model):

| Field Group | Key Fields |
|---|---|
| **Core** | `task`, `symbol`, `raw_market_snapshot`, `proposed_order`, `working_memory`, `harness`, `is_complete`, `execution_receipt` |
| **Pipeline** | `market_regime`, `regime_confidence`, `regime_action`, `multi_pair_results`, `selected_pair`, `funding_rate`, `open_interest_usd`, `liquidation_bias`, `x402_paid`, `x402_receipt`, `risk_verdict`, `risk_adjusted_params` |
| **Execution** | `binance_order_id`, `binance_fill_price`, `triangular_opportunity` |

Sub-models: `TradeOrderProposal`, `MultiPairScanResult`.

### 3.3 LLM Router — 5-Provider Failover `[IMPLEMENTED]`

File: `llm/router.py`. Automatic failover chain with configurable preferred provider:

```
Groq (llama-3.3-70b) ──▶ OpenAI (gpt-4o) ──▶ Anthropic (claude-sonnet)
      │                                              │
      ▼                                              ▼
OpenRouter (deepseek-r1) ◀────────── Ollama (llama3:latest, local)
```

| Provider | API Key Env Var | Model Env Var |
|---|---|---|
| Groq | `GROQ_API_KEY` | `GROQ_MODEL` |
| OpenAI | `OPENAI_API_KEY` | `OPENAI_MODEL` |
| Anthropic | `ANTHROPIC_API_KEY` | `ANTHROPIC_MODEL` |
| OpenRouter | `OPENROUTER_API_KEY` | `OPENROUTER_MODEL` |
| Ollama | — (local) | `OLLAMA_MODEL` |

### 3.4 MCP Server Grid `[IMPLEMENTED]`

6 servers under `crypto_pulse/mcp/`, all communicating via the `MCPClientBridge` JSON-RPC 2.0 transport:

| Server | File | Data Sources | Permission |
|---|---|---|---|
| **CoinGeckoMCP** | `coingecko_server.py` | Price, market cap, volume, 24h change, OHLC | Read-only |
| **BinanceMCP** | `binance_server.py` | Spot execution (LIMIT/MARKET/triangular arb) | Write-only |
| **BinanceFuturesMCP** | `binance_futures_server.py` | Funding rates, open interest, liquidation data (Binance, Bybit, OKX, Hyperliquid) | Read-only |
| **RegimeMCP** | `regime_server.py` | GetRegime API: regime class, intelligence briefs, crowd positioning | Read-only |
| **CoinGlassMCP** | `coinglass_server.py` | Funding/liq data aggregates | Read-only |
| **TokenIndexerMCP** | `indexer_server.py` | Universal token search with DexScreener fallback | Read-only |

### 3.5 BYOK — Multi-Tenant Credential Vault `[IMPLEMENTED]`

File: `byok/vault.py`. AES-256-GCM encrypted vault providing:

- `store_user_credentials(user_id, credentials)` — encrypts and stores per-user API keys
- `get_user_credentials(user_id)` — decrypts and returns credentials for a specific user
- `delete_user_credentials(user_id)` — removes a user's stored keys
- `has_user(user_id)` — checks if credentials exist

Uses `cryptography.hazmat` AESGCM with 12-byte nonces and associated data binding (`user_id`). Master key sourced from `VAULT_MASTER_KEY` env var, or randomly generated.

### 3.6 x402 Micropayment Protocol `[IMPLEMENTED]`

File: `x402/payment_client.py`. Integrates Coinbase AgentKit's `CdpEvmWalletProvider` + `x402_action_provider` for USDC micropayments on Base:

- `generate_x402_header()` — creates HTTP 402 Payment Required challenge headers
- `process_x402_payment()` — executes on-chain USDC transfer
- `fetch_with_x402()` — HTTP GET with automatic x402 payment retry
- Falls back to simulated mode when CDP credentials are absent

Max payment configurable via `X402_MAX_PAYMENT_USDC` (default $0.10).

### 3.7 Composio Agentic Chat — JIT Tool Discovery `[PLANNED]`

Transitioning the AI Copilot to Composio + MCP eliminates system prompt bloat and enforces granular authorization:

```
[ User Chat Query ]
       │
       ▼
┌─────────────────────────────────────────────────────────┐
│               Composio Tool Router Engine               │
│  • Semantic Tool Indexing (JIT Context Injection)       │
│  • Token Budgeting & Rate Limit Circuit Breakers        │
└────────────┬───────────────────────────────┬────────────┘
             │                               │
    [ Delegated Auth ]               [ Sandboxed Exec ]
             │                               │
             ▼                               ▼
┌─────────────────────────┐     ┌─────────────────────────┐
│ OAuth 2.0 / PKCE Vault  │     │ Python CodeInterpreter  │
│ • Key Rotation          │     │ • eBPF Isolated Container│
│ • Encrypted Session Tokens│    │ • Data & Risk Plotting  │
└─────────────────────────┘     └─────────────────────────┘
```

**Key technical pillars:**

- **JIT Tool Discovery:** Dynamically indexes tool schemas; injects only query-relevant tools into LLM context (~75% token reduction).
- **Delegated Multi-Tenant Authentication:** Manages API tokens and OAuth connections silently; raw secrets never reach LLM prompts.
- **Isolated CodeInterpreter:** Runs quantitative backtesting, yield curves, and portfolio simulations inside sandboxed Docker/eBPF containers.

---

## 4. Production Risk & Safety Stack

### 4.1 RiskVerifier — Deterministic Order Gate `[IMPLEMENTED]`

File: `devops/verifier.py`. A zero-LLM, deterministic rule engine that every proposed order must pass:

| Check | Threshold | Action on Failure |
|---|---|---|
| **Quantity > 0** | `qty > 0` | Reject with `INVALID_QUANTITY` |
| **Price > 0** | `price > 0` | Reject with `INVALID_PRICE` |
| **Capital cap** | `total_value ≤ max_allocation_usd` (default $200) | Auto-downsize |
| **Balance sufficiency** | `total_value ≤ available_balance` | Reject with `INSUFFICIENT_BALANCE` |
| **Implied slippage** | `slippage ≤ max_slippage` (default 0.5%) | Reject with `SLIPPAGE_EXCEEDED` |
| **Triangular arb minimum** | `budget ≥ $30` | Reject with `BUDGET_TOO_LOW` |
| **Triangular arb yield** | `net_yield > 0` after taker fees | Reject with `NEGATIVE_YIELD` |

Returns `(approved: bool, message: str, adjusted_params: dict)`.

### 4.2 GuardrailsManager — User-Configurable Rules `[IMPLEMENTED]`

File: `devops/guardrails.py`. Per-user or per-session safety rules:

| Rule | Default | Description |
|---|---|---|
| Max trade size | $200 USD | Hard cap on single order |
| Daily loss limit | $50 USD | Cumulative drawdown resets daily |
| Max open positions | 3 | Maximum concurrent active orders |
| Max slippage | 0.5% | Per-order slippage tolerance |
| Overnight trading | Enabled | Allows positions held through UTC midnight |
| Regime approval | Required | Requires `RegimeFilter` approval before execution |

### 4.3 FraudDetector — Anomaly Scoring `[IMPLEMENTED]`

File: `devops/fraud_detector.py`. Real-time anomaly detection computing a risk score (0.0–1.0):

| Signal | Threshold | Weight |
|---|---|---|
| Trade size vs 24h volume | `>5%` of volume → anomaly | 0.4 |
| Volatility deviation | `>15%` from mean → anomaly | 0.3 |
| Zero / negative price | `price ≤ 0` → anomaly | 0.3 |

Aggregate score ≥ 0.70 triggers rejection.

### 4.4 LoopHarness — DevOps Circuit Breaker `[IMPLEMENTED]`

File: `devops/harness.py`. Each swarm execution cycle is bounded by:

| Limit | Default | Behavior |
|---|---|---|
| Max steps | 5 | `increment_step()` returns `False` → kill-switch |
| Token budget | 50,000 | Accumulated LLM tokens across steps |
| Cost budget | $5.00 | Accumulated LLM cost across steps |
| Drawdown limit | 5% | Portfolio drawdown since cycle start |

`trigger_manual_halt()` provides an immediate kill-switch override.

### 4.5 Bear Market Shield `[IMPLEMENTED]`

The shield integrates RegimeFilter (Node 1) with RiskVerifier (Node 3) to produce a sub-200ms defensive response:

```
GetRegime API ──▶ RegimeFilter ──▶ RiskVerifier ──▶ HALT signal
   (stream)        (classify)       (enforce)        (MQTT stop)
```

- When the regime engine detects a **Bearish/Defensive** shift, the `RegimeFilter` sets `regime_action = "halt"`
- The `RiskVerifier` rejects all BUY orders with: `"REJECTED: Bear Market Shield Active — Buy orders restricted in Defensive Stance."`
- A concurrent MQTT `stop` command is dispatched to all Hummingbot instances to cancel active limit orders
- The `FraudDetector` concurrently monitors for anomalous volume/volatility spikes as an early-warning cross-check

### 4.6 Audit Logger `[IMPLEMENTED]`

File: `devops/audit_logger.py`. Every swarm decision and execution is logged with:

- Timestamp, step number, node name
- LLM prompt tokens + cost (per-provider breakdown)
- Risk verdict + adjusted parameters
- Execution order ID + fill price + receipt

All logs are shipped to:
- **Structured JSON files** in `./logs/`
- **OpenTelemetry spans** (when `OTEL_ENABLED=true`)
- **LangSmith traces** (when `LANGCHAIN_TRACING_V2=true`)

---

## 5. Strategy Portfolio

### 5.1 Implemented Python Strategies `[IMPLEMENTED]`

Located at `crypto_pulse/strategies/`:

| Strategy | File | Mechanics | Trigger Conditions |
|---|---|---|---|
| **RSIStrategy** | `rsi_strategy.py` | 14-period RSI | BUY at RSI < 30, SELL at RSI > 70 |
| **MACDStrategy** | `macd_strategy.py` | MACD crossover (12/26/9) | BUY on bullish crossover, SELL on bearish |
| **EnsembleStrategy** | `ensemble.py` | 50/50 weighted RSI + MACD | Final signal if confidence ≥ 0.4 |
| **TriangularArbitrageScanner** | `triangular_arbitrage.py` | Intra-exchange 3-leg scanner | Net yield > 0.15% after taker fees |

### 5.2 Hummingbot V2 Script Framework `[IMPLEMENTED]`

The platform integrates with Hummingbot via:

- **MQTT remote control** (`crypto_pulse/mqtt/`): `start` / `stop` / `strategy` commands over Mosquitto broker
- **Connector YAMLs** (`hummingbot_files/hummingbot_conf/connectors/`): Exchange API keys written by the API, read by hummingbot at runtime
- **Strategy scripts** (`hummingbot_files/hummingbot_scripts/`): V2 Python scripts consumed by `hummingbot_quickstart.py --v2`
- **Active strategy config** (`active_strategy.yml`): Written by the API `/market/arbitrage/strategy` endpoint, tells hummingbot which script to run

API endpoints for strategy management:

| Endpoint | Method | Purpose |
|---|---|---|
| `/api/v1/market/arbitrage/strategy` | POST | Switch active strategy (TriangularArb / FundingRateArb / CrossExchangeArb / GridTrader) |
| `/api/v1/market/arbitrage/control` | POST | Start/stop the arbitrage engine via MQTT |
| `/api/v1/market/arbitrage/status` | GET | Connected exchanges, active strategy, trade count, accumulated gains |
| `/api/v1/market/arbitrage/connect` | POST | Write exchange API keys to connector YAML |
| `/api/v1/market/arbitrage/connectors` | GET | List connected exchanges |

### 5.3 Advanced Strategies — Planned `[PLANNED]`

#### 5.3.1 Avellaneda-Stoikov Market Maker

Implements the classic quantitative market-making framework:

- **Mechanism:** Adjusts bid/ask spreads dynamically based on real-time inventory skew (`q`) and market volatility (`σ`). If the bot accumulates excessive inventory (`q > 0`), spreads shift lower to favor selling, neutralizing inventory.
- **Application:** Automated liquidity provision on altcoin pairs (SOL/USDT, NEAR/USDT) with minimized directional exposure.
- **Inputs from AI Swarm:** Volatility forecast (`σ`), position skew target, max spread width.
- **Hummingbot V2 Controller:** Custom `AvellanedaStoikovController` with `bid_spread`, `ask_spread`, `order_refresh_time`, `inventory_target_base_pct` parameters streamed via MQTT.

#### 5.3.2 Statistical Arbitrage (Pairs Trading)

Mean-reversion strategy on cointegrated asset pairs:

- **Mechanism:** Monitors Z-score of the price spread for cointegrated pairs (ETH/SOL, ARB/OP). When spread diverges past ±2σ, goes long the underperformer and short the overperformer via perp futures.
- **Application:** Delta-neutral yield generation independent of macro trend direction.
- **Inputs from AI Swarm:** Candidate pair selection, cointegration confidence score, Z-score thresholds.
- **Hummingbot V2 Controller:** Custom `StatArbController` with `zscore_entry`, `zscore_exit`, `position_ratio`, `hedge_ratio` parameters.

#### 5.3.3 Perp-DEX vs CEX Cross-Venue Arbitrage

Exploits microsecond price and funding rate lags between venues:

- **Mechanism:** Monitors real-time liquidity pools on Hyperliquid/dYdX vs Binance/Bybit order books. Executes dual-leg trades when DEX spot/perp prices lag CEX price discovery by >0.15%.
- **Application:** High-frequency latency arbitrage and cross-venue funding rate extraction.
- **Inputs from AI Swarm:** Venue latency estimates, liquidity depth thresholds, funding rate divergence signals.

#### 5.3.4 Liquidation Cascade Wick Capture

Passive capital deployment during extreme market deleveraging:

- **Mechanism:** Tracks large perp order book liquidations via WebSocket streams. When a cascade triggers a temporary price dump, places aggressive buy limit orders inside deep order book gaps, selling as soon as price rebounds to mean levels.
- **Application:** Capturing flash crashes on high-beta altcoins.
- **Inputs from AI Swarm:** Liquidation velocity, order book gap depth, mean reversion probability.

#### 5.3.5 TWAP / VWAP Order Slicing

Institutional-grade execution to minimize market impact:

- **Mechanism:** **TWAP**: Slices a large trade (e.g., $100k USDT → BTC) into randomized micro-orders over a configurable window. **VWAP**: Scales trade sizes based on real-time order book volume profiles.
- **Application:** Position building or treasury rebalancing for whales, DAOs, fund managers.
- **Inputs from AI Swarm:** Total size, time window, urgency factor (aggressive vs passive).

#### 5.3.6 Multi-Leg Triangular Arbitrage

Extension of the existing scanner into automated execution:

- **Mechanism:** Continuously checks loop order book liquidity across triplets (BTC/USDT → ETH/BTC → ETH/USDT). When net profit after taker fees exceeds threshold, executes all three legs atomically.
- **Application:** Risk-free cash flow generation without cross-exchange transfer latency.
- **Note:** The scanner (existing) detects opportunities; this strategy adds automated atomic execution via Hummingbot.

---

## 6. Enterprise Features — Planned Modules

### 6.1 WhaleWatch Intelligence Engine `[PLANNED]`

Whale activity spans two categories: on-chain large transfers and exchange order book walls.

**Data Pipeline:**

```
Alchemy/QuickNode WebSocket ──▶ Transfer Filter (>$100k) ──▶ AI Clustering
Binance Depth Stream              (5-Node Swarm)
  (@depth20)
       │
       ▼
┌──────────────────────────────────────────────────────────┐
│  Buy/Sell Pressure Score (0.0–1.0)                      │
│  • Exchange Inflow rate  → Sell Risk (negative)          │
│  • Exchange Outflow rate → Accumulation (positive)       │
│  • OTC Wallet Shuffle    → Neutral (low signal)          │
│  • Order Book Wall depth → Support/Resistance levels     │
└──────────────────────────────────────────────────────────┘
```

**Outputs:**
- Real-time push to dashboard (`/api/v1/whale/stream`)
- Telegram alert when pressure score exceeds configurable threshold
- Historical whale activity heatmap (per-pair, per-wallet)

**Integration Points:**
- New `mcp/whale_server.py` (ingests on-chain RPC + exchange depth)
- New `frontend/src/components/widgets/WhaleWatchPanel.tsx`
- New `swarm/agents.py` node: `WhaleAnalyzer` (optional 6th node, can be injected between Strategist and RiskManager)

### 6.2 Binance Copy Trading Pipeline `[PLANNED]`

Enables subscribers to mirror master trader positions automatically:

```
Master Trade Executed
       │
       ▼
Broadcast Event (Redis Stream: copy_trade:signals)
       │
       ▼
Risk Engine per Subscriber (enforce plan caps)
       │
       ▼
KMS API Key Fetch (decrypt in isolated container)
       │
       ▼
Parallel Execution Workers (token-bucket rate limiter)
```

**Key Technical Primitives:**

| Component | Implementation |
|---|---|
| **Multi-Tenant KMS** | AWS KMS or HashiCorp Vault — keys decrypted in-memory only inside isolated execution containers |
| **Rate Limit Management** | Distributed token-bucket algorithm across worker pool (Binance weight: 1,200/min per IP) |
| **Slippage Enforcement** | Auto-cancel if fill rate exceeds subscriber's configured slippage tolerance (>0.5%) |
| **Plan Entitlements** | RBAC limiting max leverage, allocation size, execution delay per subscription tier |

**API Endpoints:**
- `POST /api/v1/copy/register` — Register as master or subscriber
- `GET /api/v1/copy/leaderboard` — Top master traders by ROI, drawdown, win rate
- `POST /api/v1/copy/subscribe/{master_id}` — Subscribe to a master trader
- `DELETE /api/v1/copy/unsubscribe/{master_id}` — Unsubscribe

### 6.3 Meme Coin & Airdrop AlphaScanner `[PLANNED]`

Two-track pipeline for early alpha discovery:

#### Track A: Meme Coin Tracker (Solana & EVM)

```
DexScreener / Pump.fun WebSocket
       │
       ▼
New Pair Ingestion (Raydium, Uniswap v3/v4)
       │
       ▼
Safety Shield Pipeline:
  1. Mint Authority Check    → revoked?
  2. Freeze Authority Check  → disabled?
  3. LP Lock Verification    → burned / locked in Team Finance?
  4. Top 10 Holder Analysis  → >15% concentration?
  5. Social Sentiment        → AI hype score from X/Telegram
       │
       ▼
┌──────────────────────────────────────────────────────────┐
│  Safety Score (0–100)                        │
│  • ≥80: Green (safe to trade)                           │
│  • 50–79: Yellow (caution)                              │
│  • <50: Red (blocked by RiskVerifier)                   │
└──────────────────────────────────────────────────────────┘
```

#### Track B: Airdrop Eligibility Engine

- **Wallet Eligibility Checker:** Scans connected user Web3 addresses against known testnets and protocol snapshots (LayerZero, Hyperliquid, Linea, Scroll)
- **Interactive Task Checklist:** Step-by-step guides inside dashboard ("Provide LP on Protocol X to qualify for Q3 Snapshot")
- **Notification:** Telegram push when a new eligible airdrop is detected for the user's wallet

**API Endpoints:**
- `GET /api/v1/alpha/new-pairs` — Recent pairs with safety scores
- `POST /api/v1/alpha/audit` — On-demand contract safety audit
- `GET /api/v1/alpha/airdrops/{wallet}` — Airdrop eligibility for a wallet

### 6.4 Composio Agentic Chat `[PLANNED]`

Integrating Composio with the existing AI Copilot (`ChatAssistant.tsx`) to enable:

| Capability | Current Implementation | With Composio |
|---|---|---|
| Tool discovery | Hardcoded function schemas in system prompt | JIT semantic filtering (~75% token reduction) |
| Auth management | Raw API keys in `.env` | Delegated OAuth 2.0 / PKCE with silent refresh |
| Code execution | Server-side Python (RCE risk) | Isolated eBPF/Docker sandbox |
| SaaS integrations | Manual webhook code | 200+ pre-built integrations (Slack, Linear, GitHub, Notion) |

**Architecture:**

```
ChatAssistant.tsx ──▶ FastAPI /chat ──▶ LLM Router
                                             │
                                        Composio SDK
                                             │
                              ┌──────────────┴──────────────┐
                              │                              │
                     OAuth Vault                      CodeInterpreter
                     (token rotation)                 (sandboxed Python)
```

### 6.5 Telegram Interactive Command Hub `[PLANNED]`

Extending the existing `@CryptoPulseBot` from passive alerts to interactive control:

| Command | Purpose |
|---|---|
| `/start <OTP>` | Link Telegram to dashboard (existing) |
| `/balance` | Query portfolio balance across connected exchanges |
| `/pause` | Pause all active strategies (Bear Market Shield by chat) |
| `/swap <amount> <from> <to>` | Execute quick swap (e.g., `/swap 50 USDT BTC`) |
| `/approve <signal_id>` | Approve a copy-trade signal from a master trader |
| `/status` | Current regime stance, active strategies, P&L summary |

All commands routed through existing `POST /api/v1/chat` endpoint with MCP-tool dispatch.

---

## 7. Event-Driven Architecture — Redis 8.x

### 7.1 Priority Task Queues `[PLANNED]`

Replacing the current fire-and-forget HTTP/RPC dispatch with a multi-tier Redis priority queue system:

```
Queue                    Priority   Consumers
─────────────────────────────────────────────────────
task_queue:critical      HIGHEST    RiskVerifier, HALT handler
task_queue:trading       HIGH       Hummingbot executor, arbitrage filler
task_queue:routine       LOW        Telegram push, cache warming, data sync
```

**Worker loop** polls in strict priority order using `BRPOP` with a 1s timeout. Critical tasks (Bear Market Shield, emergency halt) never wait behind routine notifications.

### 7.2 Redis Streams — Guaranteed Delivery `[PLANNED]`

Replacing standard Pub/Sub (fire-and-forget) with Redis Streams:

| Pattern | Standard Pub/Sub | Redis Streams |
|---|---|---|
| Message loss | Lost if consumer disconnected | **Zero loss** — persisted in append-only log |
| Replay | Not possible | `XREADGROUP` from last acknowledged ID |
| Consumer groups | Not supported | `XREADGROUP` with `XACK` |
| Backpressure | Drop oldest | Configurable `MAXLEN ~ 10000` |

**Stream definitions:**

```
stream:trade_events     → XADD event_type=TRADE_EXECUTED pair=BTCUSDT amount=500
stream:regime_updates   → XADD event_type=REGIME_SHIFT stance=DEFENSIVE confidence=0.92
stream:whale_alerts     → XADD event_type=WHALE_MOVE tx_hash=0x... value_usd=250000
stream:copy_signals     → XADD event_type=COPY_SIGNAL master_id=... pair=SOLUSDT
```

### 7.3 Distributed Locks — Swarm Consensus `[PLANNED]`

`SET NX` (Redlock pattern) prevents duplicate execution when multiple swarm workers detect the same opportunity:

```
lock:arb_opportunity:BTC-USDT   TTL: 500ms
lock:copy_signal:id_12345       TTL: 1000ms
lock:whale_event:tx_hash        TTL: 2000ms
```

### 7.4 Shared State Hashes `[PLANNED]`

All microservices read system state in sub-millisecond time without database hits:

```
HSET regime:current status "DEFENSIVE" fear_greed 28 confidence 0.85
HSET positions:BTCUSDT side "LONG" entry_price 64300 size_usd 200
HSET exchange:binance funding_rate 0.0001 next_funding_ts 1698393600
```

### 7.5 Redis Container Configuration `[PLANNED]`

```yaml
redis:
  image: redis:8.0-alpine
  container_name: crypto-pulse-redis
  ports:
    - "6379:6379"
  volumes:
    - redis_vault_data:/data
  command: redis-server --appendonly yes --requirepass ${REDIS_PASSWORD}
  networks:
    - backend-net
```

---

## 8. Dashboard & UI Feature Map

### 8.1 Current UI — Implemented Widgets `[IMPLEMENTED]`

**18 React widgets across 5 pages:**

| Page (Route) | Widgets |
|---|---|
| **Home** (`/`) | PriceTicker, StatsBar, FeatureGrid, SecurityShowcase, EcosystemShowcase, CTASection, WhopPricing |
| **Dashboard** (`/dashboard`) | PriceTicker, MarketSentiment, SwapCard, TelegramLinkCard, DeveloperCLIDrawer |
| **Arbitrage** (`/arbitrage`) | NativeArbControl, ExchangeConnector, ExchangeComparison, TriangularArbWidget |
| **Strategies** (`/strategies`) | FundingRateArbWidget, CrossExchangeArbWidget, GridTraderWidget |
| **Assistant** (`/assistant`) | ChatAssistant, WhopSubscriptionStatus |

### 8.2 Planned UI Upgrades `[PLANNED]`

#### 8.2.1 Market Overview — Tabbed Watchlist

Upgrade the fixed 3-coin card layout to a dynamic multi-tab component:

```
┌─────────────────────────────────────────────────────────────────┐
│ [Watchlist ⭐] [Top Movers 📈] [Arb Hotlist 🔥] [Sector: L1/L2] │
├─────────────────────────────────────────────────────────────────┤
│  BTC $64,534   ETH $1,917    SOL $74.00    SUI $1.42           │
│  ▁▂▃▄▅▆▇██    ▇▆▅▄▃▂▁▁     ██▇▆▅▄▃▂▁    ▁▂▃▄▅▆▇██            │
│  Fund +0.01%   Fund +0.02%  Fund -0.01%   Fund +0.08%         │
│  [Bullish 🟢]  [Arb 0.38%]  [Vol Spike 🟡] [Whale Accum]      │
└─────────────────────────────────────────────────────────────────┘
```

| Feature | Implementation |
|---|---|
| **24h SVG Sparklines** | React `canvas` or inline SVG rendering from `/api/v1/market/prices` OHLC data |
| **AI Signal Badges** | Per-coin badges for funding rate, volatility, regime signal, whale activity |
| **One-Click Telegram Alert** | Bell icon → sets price threshold alert via `POST /api/v1/telegram/alert` |
| **Contract Address Search** | Input field → queries CoinGecko MCP + TokenIndexer MCP |
| **Card / Table / Heatmap toggle** | View mode switcher using CSS Grid / flexbox |

#### 8.2.2 Paper Trading Sandbox

A global toggle in the header that, when enabled:

- Overrides `mode` in settings from `paper`/`live` to `sandbox`
- Disables all write operations to exchange APIs (`BinanceMCP` returns simulated fills)
- Shows "SANDBOX" watermark in the UI
- Logs all simulated fills to a separate audit trail

**Implementation:**
- Frontend: `PaperTradingToggle.tsx` → sets `localStorage.sandbox_mode = "true"`
- Backend: `POST /api/v1/sandbox/toggle` → updates `SandboxMiddleware`
- Middleware: intercepts all `BinanceMCP` calls, returns simulated fill receipts

#### 8.2.3 Triangular Arbitrage — DAG Visualizer

Interactive directed-acyclic-graph rendering of triangular routes:

```
USDT ──(1)──▶ BTC
  ▲            │
  │            │
 (3)           │
  │            ▼
  └────◀── ETH ◀──(2)
```

Each leg shows: price, taker fee, slippage estimate at current budget. Hovering displays order book depth for that leg.

**Implementation:** React Flow or custom SVG rendering from `/api/v1/market/triangular-scan` response.

#### 8.2.4 WhaleWatch Panel

New widget displaying:

- Real-time whale transfer feed (amount, token, from/to labels)
- Buy/Sell Pressure Score gauge for the current pair
- Order book wall depth visualization (bid/ask ladder with wall markers)
- Historical whale activity heatmap (24h / 7d)

#### 8.2.5 Exchange Connector — KMS Status Badge

When a KMS/vault backend is configured, the ExchangeConnector shows a "🔒 Vault-Protected" badge instead of encrypting keys in the browser session.

---

## 9. Subscription Entitlements Matrix

| Feature Module | Free Plan | Pro Plan ($49/mo) | Enterprise / VIP ($199/mo) |
|---|---|---|---|
| **Market Data** | BTC, ETH, SOL only | Top 50 coins | Unlimited + custom feeds |
| **WhaleWatch Alerts** | 15-min delayed (>$1M) | Real-time (>$500k) | Real-time (>$50k) + WebSocket feed |
| **Copy Trading** | Manual signal alerts only | Auto-copy up to 3 masters | Unlimited + priority queue |
| **Meme & DEX Scanner** | Delayed (24h old pairs) | Real-time + safety audit | Auto-snipe + dedicated node |
| **AI Strategy Execution** | Grid trading only | Dynamic V2 tuning | Custom MCP tools + dedicated swarm node |
| **Telegram Alerts** | Trade fills only | Full interactive commands | Priority webhook dispatch |
| **Historical Backtesting** | 7 days | 90 days | Unlimited |
| **API Rate Limit** | 10 req/min | 100 req/min | 1000 req/min |
| **Concurrent Strategies** | 1 | 3 | Unlimited |

---

## 10. Implementation Roadmap

### Phase 1 — Foundation & Infrastructure

| Item | Effort | Dependencies |
|---|---|---|
| Add Redis 8.x container to docker-compose | Small | None |
| Implement priority queues & stream engine (`core/redis_stream.py`) | Medium | Redis container |
| Implement async worker loop with priority polling (`core/task_worker.py`) | Medium | Redis streams |
| Migrate MQTT dispatch to Redis Streams (guaranteed delivery) | Medium | Redis streams |
| Write 6 Hummingbot V2 strategy scripts (Avellaneda-Stoikov, StatArb, Perp-DEX Arb, Liquidation Capture, TWAP/VWAP, Triangular) | Large | Hummingbot script engine |
| Market Overview: SVG sparkline charts + tabbed watchlist | Medium | Backend OHLC endpoint |
| Paper Trading Sandbox toggle | Medium | BinanceMCP simulated mode |

### Phase 2 — Agent Governance & Alpha Engines

| Item | Effort | Dependencies |
|---|---|---|
| Deploy Composio Tool Router with JIT schema injection | Large | Composio SDK |
| Integrate AWS KMS / HashiCorp Vault for key management | Medium | Cloud provider account |
| WhaleWatch: on-chain RPC WebSocket listeners | Medium | Alchemy/QuickNode API key |
| WhaleWatch: dashboard widget + pressure score API | Medium | Whale data pipeline |
| AlphaScanner: contract safety check pipeline | Medium | DexScreener webhook |
| DAG visualizer for triangular routes | Medium | Existing triangular scanner |
| Telegram interactive command hub | Medium | Composio/MCP dispatch |

### Phase 3 — Enterprise Execution & Automation

| Item | Effort | Dependencies |
|---|---|---|
| Copy Trading: multi-tenant KMS + worker pool | Large | Phase 2 KMS + Redis worker |
| Copy Trading: leaderboard + subscription API | Medium | Copy trading engine |
| AlphaScanner: airdrop eligibility engine | Medium | Wallet snapshot data |
| AlphaScanner: auto-snipe bot | Large | Phase 2 safety checks |
| Market Overview: AI signal badges + whale heatmap | Medium | WhaleWatch + Regime API |
| Mobile push notifications (optional) | Medium | FCM / APNs integration |

---

## 11. Verification & Testing

### 11.1 Existing Test Suite `[IMPLEMENTED]`

**26 test files** under `tests/`, all passing with `asyncio_mode = "auto"`:

| Category | Files |
|---|---|
| **Swarm** | `test_5node_graph.py`, `test_swarm_graph.py` |
| **Risk** | `test_verifier.py`, `test_fraud_detector.py`, `test_guardrails.py`, `test_harness.py`, `test_audit_logger.py` |
| **API** | `test_api_routes.py`, `test_gui_arbitrage_routes.py`, `test_telegram_routes.py` |
| **Vault** | `test_byok_vault.py` |
| **Payments** | `test_x402.py` |
| **Strategies** | `test_strategies.py`, `test_triangular_arbitrage.py` |
| **MCP** | `test_mcp.py`, `test_coinglass_mcp.py`, `test_regime_mcp.py`, `test_token_indexer.py` |
| **LLM** | `test_llm_router.py`, `test_vector_rag.py`, `test_web_search.py` |
| **Streaming** | `test_websocket.py` |
| **Bot** | `test_bot_multi_pair.py` |
| **Infra** | `test_compactor.py`, `test_webhook.py` |

### 11.2 Planned Tests `[PLANNED]`

| Module | Test Coverage |
|---|---|
| Redis streams | Priority queue ordering, stream replay, XACK acknowledgment |
| WhaleWatch | RPC ingestion, pressure score calculation, alert dispatch |
| Copy Trading | Race condition (duplicate execution), rate limiter, slippage enforcement |
| AlphaScanner | Contract audit pipeline, safety scoring, edge cases |
| Composio | JIT tool selection accuracy, OAuth token refresh, sandbox isolation |
| Hummingbot V2 scripts | Dry-run execution, fill simulation, error recovery |
| Sandbox mode | All endpoints return simulated fills, no real API calls |

### 11.3 Testing Philosophy

- **Every LLM component** has a deterministic fallback test (no API key required)
- **Risk components** are exhaustively unit-tested (pure functions, no I/O)
- **Swarm integration** tests verify graph routing and state transitions with mocked MCP responses
- **MCP servers** have simulated fallback modes for offline development
- **New modules** follow the same pattern: unit tests for logic, integration tests with mocked I/O, E2E tests for critical paths

---

> **Document version:** 1.0.0
> **Last updated:** July 2026
> **Status:** Living document — update as features progress from [PLANNED] to [IMPLEMENTED].
