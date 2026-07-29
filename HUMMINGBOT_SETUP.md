# Hummingbot High-Frequency Micro-Arbitrage Integration Guide

This guide details how to launch and operate **Hummingbot** alongside **Crypto Pulse 2026** for sub-$100 micro-budget portfolios ($30 to $100 capital).

---

## 🛠️ Hummingbot Architecture Overview

Hummingbot provides open-source, zero-licensing-fee high-frequency trading (HFT) infrastructure. In **Crypto Pulse 2026**, Hummingbot acts as a high-frequency execution engine for intra-exchange triangular arbitrage loops:

```
┌─────────────────────────┐       ┌─────────────────────────┐       ┌─────────────────────────┐
│   Crypto Pulse Swarm    │ ────► │  Hummingbot Script      │ ────► │  Central Limit Order    │
│   (Strategist + Risk)   │       │  (small_budget_tri_arb) │       │  Book (Binance/OKX/Bybit)│
└─────────────────────────┘       └─────────────────────────┘       └─────────────────────────┘
```

---

## 🚀 Quick Start via Docker Compose

Hummingbot is pre-configured as a container service inside [`docker-compose.yml`](file:///home/giftmpho/crypto%20pulse%202026/docker-compose.yml):

```bash
# 1. Start all containers including Hummingbot
docker compose up -d

# 2. Attach to the Hummingbot container CLI interface
docker attach crypto-pulse-hummingbot
```

---

## 📜 Hummingbot Micro-Arbitrage Script

Location: [`hummingbot_files/hummingbot_scripts/small_budget_triangular_arb.py`](file:///home/giftmpho/crypto%20pulse%202026/hummingbot_files/hummingbot_scripts/small_budget_triangular_arb.py)

### Script Features
- **High-Precision Decimal Math**: Calculates 3-leg trade returns (`Leg 1: USDT → ALT`, `Leg 2: ALT → BTC`, `Leg 3: BTC → USDT`) without floating-point rounding errors.
- **Taker Fee Deductions**: Factors in exchange taker fees (0.075% per leg).
- **0.15% Clean Net Yield Bar**: Executes order loops only when net yield exceeds exchange fees.

---

## 🔒 Security & Exchange API Best Practices

1. **Read/Trade Permissions Only**: Generate exchange API keys with **Read** and **Trade (Spot & Futures)** permissions. **NEVER enable Withdrawals**.
2. **Paper Trading Mode First**: `paper_trade_enabled: true` is set by default in [`hummingbot_files/hummingbot_conf/conf_client.yml`](file:///home/giftmpho/crypto%20pulse%202026/hummingbot_files/hummingbot_conf/conf_client.yml).
3. **Fee Rebate Optimization**: Use broker referral codes (Binance, OKX, Bybit) for an extra 10–20% taker fee rebate to maximize net profit margins.
