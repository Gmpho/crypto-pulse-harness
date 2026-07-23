---
name: crypto-agentic-integrations
description: Integration standards for GetRegime market intelligence, CoinGecko AI tools (Agent SKILL, MCP, x402), and Binance Ecosystem (Skills Hub, Web3 Wallet, CLI, Write Vault).
---

# Crypto Agentic Integrations (GetRegime + CoinGecko + Binance)

Guidelines for pairing GetRegime macro classification with CoinGecko market intelligence and Binance execution inside autonomous agentic swarms.

## 1. GetRegime Market Intelligence (`https://getregime.com`)
- **Core API (`/api/v1/market/regime`)**: Provides macro regime classification (`bull`, `bear`, `chop`), confidence score (0–1), and action (`long_bias`, `short_bias`, `hold`/`neutral`).
- **10-Indicator Signal Decomposition**: Combines DXY, SPX, funding rates, liquidation imbalance, Fear & Greed index, DeFi TVL, and stablecoin flows.
- **Pro Intelligence (`/intelligence/brief` & `/intelligence/crowd-positioning`)**: Delivers macro divergence briefs and funding bias metrics.
- **Quickstart & Referral**: Docs at `https://getregime.com/quickstart?ref=a7ff37ab`.

## 2. CoinGecko AI Tool Stack
- **Agent SKILL (`coingecko/skills`)**: Installed via `npx skills add coingecko/skills -g -y`.
- **MCP Data Server**: Connects to `https://mcp.api.coingecko.com/mcp` for real-time prices and GeckoTerminal DEX liquidity pools.
- **CoinGecko CLI (`cg` v1.1.7)**: Local CLI tool at `/usr/local/bin/cg` for price feeds (`cg price`), trending tokens (`cg trending`), and TUI interface (`cg tui markets`).
- **x402 Micropayments Protocol**: Settles HTTP 402 payment challenges via `coinbase-agentkit` USDC on Base.

## 3. Binance Ecosystem Tool Stack
- **Binance Skills Hub (`binance-skills-hub`)**: Installed via `npx skills add https://github.com/binance/binance-skills-hub` (17 skills).
- **Binance Web3 (`binance-web3`)**: Multi-chain wallet tracking, token swaps, and smart contract security audits.
- **Binance CLI (`@binance/binance-cli`)**: Interactive terminal interface (`npx -y @binance/binance-cli -i`).
- **Binance MCP Execution Vault**: Write-only MCP server encapsulating `binance-connector` Python SDK with HMAC-SHA256 signing.

## 4. Unified 5-Node Swarm Architecture
```
RegimeFilter (GetRegime API + CoinGlass)
    ↓
Strategist (Top-10 Scan + OpenAI GPT-4o / Claude Sonnet)
    ↓
RiskManager (Deterministic Out-of-Band Risk Gatekeeper)
    ↓
x402Payer (Coinbase AgentKit USDC Micropayment on Base)
    ↓
BinanceExec (Binance MCP Signed Order Vault)
```
