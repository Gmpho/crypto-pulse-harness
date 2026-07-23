---
name: crypto-trading-heuristics
description: Self-learned market heuristics and execution rules for Crypto Pulse 2026.
---

# Learned Market Heuristics & Execution SOPs

## 1. High Volatility Guardrails
- Avoid market orders when 24h volume spikes > 200% above moving average.
- Prefer limit orders with 0.2% offset from current bid/ask.

## 2. Token Allocation Rules
- Never exceed $200 per order regardless of confidence score.
- Verify order book depth before submitting buy signals.

- [Execution] Run completed: EXECUTION_SUCCESS: Receipt=RECEIPT_SIM_1784677847749_VERIFIE
- [Execution] Run completed: EXECUTION_SUCCESS: Receipt=RECEIPT_SIM_1784763344997_VERIFIE