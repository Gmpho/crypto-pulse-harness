"""Agent-to-Agent (A2A) Swarm Agent Nodes — 5-Node Pipeline.

Topology: RegimeFilter → Strategist → RiskManager → x402Payer → BinanceExec
"""

import logging
import re
from typing import Dict, Any, List, Optional

from crypto_pulse.swarm.state import BotState, TradeOrderProposal, MultiPairScanResult
from crypto_pulse.context.compactor import compact_market_payload
from crypto_pulse.mcp.coingecko_server import CoinGeckoMCPServer
from crypto_pulse.mcp.binance_server import BinanceMCPServer
from crypto_pulse.mcp.binance_futures_server import BinanceFuturesMCPServer
from crypto_pulse.mcp.regime_server import RegimeMCPServer
from crypto_pulse.devops.verifier import RiskVerifier
from crypto_pulse.context.skill_memory import SkillMemoryManager
from crypto_pulse.strategies.ensemble import EnsembleStrategy
from crypto_pulse.strategies.triangular_arbitrage import TriangularArbitrageScanner
from crypto_pulse.llm.router import LLMRouter
from crypto_pulse.x402.payment_client import X402PaymentClient
import pandas as pd

logger = logging.getLogger(__name__)

TOP_COINS = ["bitcoin", "ethereum", "solana", "ripple", "cardano",
             "avalanche", "polkadot", "chainlink", "dogecoin", "polygon"]

SYMBOL_MAP = {
    "bitcoin": "BTCUSDT", "ethereum": "ETHUSDT", "solana": "SOLUSDT",
    "ripple": "XRPUSDT", "cardano": "ADAUSDT", "avalanche": "AVAXUSDT",
    "polkadot": "DOTUSDT", "chainlink": "LINKUSDT", "dogecoin": "DOGEUSDT",
    "polygon": "POLUSDT",
}


class SwarmAgents:
    """Encapsulates all 5 agent nodes for the A2A swarm pipeline."""

    def __init__(
        self,
        coingecko_mcp: CoinGeckoMCPServer,
        binance_mcp: BinanceMCPServer,
        binance_futures_mcp: BinanceFuturesMCPServer,
        regime_mcp: RegimeMCPServer,
        verifier: RiskVerifier,
        skill_memory: SkillMemoryManager,
        llm_router: LLMRouter,
        x402_client: X402PaymentClient,
    ):
        self.coingecko_mcp = coingecko_mcp
        self.binance_mcp = binance_mcp
        self.binance_futures_mcp = binance_futures_mcp
        self.regime_mcp = regime_mcp
        self.verifier = verifier
        self.skill_memory = skill_memory
        self.llm_router = llm_router
        self.x402_client = x402_client
        self.strategy = EnsembleStrategy()
        self.triangular_scanner = TriangularArbitrageScanner(starting_capital_usd=30.0)

    @staticmethod
    def _parse_llm_side(content: str) -> Optional[str]:
        """Extract the LLM's SIDE decision. No parseable decision -> no trade."""
        if not content:
            return None
        match = re.search(r"\bSIDE\s*[:=]\s*(BUY|SELL|HOLD)\b", content, re.IGNORECASE)
        if match:
            return match.group(1).upper()
        # Accept a bare direction only when it is the entire short response.
        bare = content.strip().upper()
        return bare if bare in ("BUY", "SELL", "HOLD") else None

    # ──────────────────────────────────────────────
    # NODE 1: RegimeFilter — Pre-trade market regime gate
    # ──────────────────────────────────────────────
    async def regime_filter_agent(self, state: BotState) -> Dict[str, Any]:
        logger.info("[A2A NODE 1] RegimeFilter activated.")
        if not state.harness.increment_step(tokens_used=50, cost_usd=0.001):
            return {"next_node": "END", "is_complete": True,
                    "execution_receipt": f"HALTED: {state.harness.halt_reason}"}

        regime_data = await self.regime_mcp.fetch_regime()
        regime = regime_data.get("regime", "unknown")
        confidence = regime_data.get("confidence", 0)

        state.market_regime = regime
        state.regime_confidence = confidence
        state.regime_action = regime_data.get("action", "neutral")

        logger.info(f"Market regime: {regime} ({confidence}% confidence)")

        if regime == "bear":
            logger.warning("Bear regime detected — skipping entries.")
            state.working_memory.append({
                "step": state.harness.step_count,
                "node": "RegimeFilter", "observation": f"BEAR regime ({confidence}%) — halting"
            })
            return {"next_node": "END", "is_complete": True,
                    "market_regime": regime, "regime_confidence": confidence,
                    "working_memory": state.working_memory, "harness": state.harness,
                    "execution_receipt": f"HALTED_BEAR_REGIME_{confidence}"}

        if regime == "chop":
            logger.info("Chop regime — reducing position size.")
            state.harness.max_steps = min(state.harness.max_steps, 3)

        crowd_data = await self.regime_mcp.fetch_crowd_positioning()
        state.liquidation_bias = crowd_data.get("liquidation_imbalance", "NEUTRAL")

        state.working_memory.append({
            "step": state.harness.step_count, "node": "RegimeFilter",
            "observation": f"Regime={regime} confidence={confidence}%"
        })

        fut_data = await self.binance_futures_mcp.fetch_funding_rates("BTC")
        rates = fut_data.get("funding_rates", [])
        if rates and isinstance(rates, list):
            state.funding_rate = sum(
                abs(r.get("rate", 0)) for r in rates if isinstance(r, dict)
            ) / max(len(rates), 1)

        oi_data = await self.binance_futures_mcp.fetch_open_interest("BTC")
        state.open_interest_usd = oi_data.get("open_interest_usd", 0)

        return {"market_regime": regime, "regime_confidence": confidence,
                "regime_action": state.regime_action, "funding_rate": state.funding_rate,
                "open_interest_usd": state.open_interest_usd,
                "liquidation_bias": state.liquidation_bias,
                "harness": state.harness, "working_memory": state.working_memory,
                "next_node": "Strategist"}

    # ──────────────────────────────────────────────
    # NODE 2: Strategist — Multi-pair scanning + LLM proposal
    # ──────────────────────────────────────────────
    async def strategist_agent(self, state: BotState) -> Dict[str, Any]:
        logger.info("[A2A NODE 2] Strategist activated.")
        if not state.harness.increment_step(tokens_used=450, cost_usd=0.005):
            return {"next_node": "END", "is_complete": True,
                    "execution_receipt": f"HALTED: {state.harness.halt_reason}"}

        multi_results: List[MultiPairScanResult] = []
        for coin_id in TOP_COINS:
            raw = await self.coingecko_mcp.fetch_market_snapshot(coin_id=coin_id)
            price = raw.get("price_usd", 0)
            if price <= 0:
                continue

            compacted = compact_market_payload(raw)
            trend = raw.get("trend", "NEUTRAL")
            symbol = SYMBOL_MAP.get(coin_id, f"{coin_id.upper()}USDT")

            # Real candles only. If the feed is unavailable we skip the coin
            # instead of inventing a price series to trade on.
            ohlcv = await self.coingecko_mcp.fetch_ohlcv(symbol=symbol)
            if ohlcv.get("status") != "SUCCESS" or not ohlcv.get("candles"):
                logger.warning(f"Skipping {symbol}: no real OHLCV available")
                continue
            df = pd.DataFrame(ohlcv["candles"])
            signal, confidence, meta = self.strategy.evaluate(df)

            multi_results.append(MultiPairScanResult(
                symbol=symbol, price_usd=price, signal=signal, confidence=confidence,
                volume_24h=raw.get("24h_volume", 0), trend=trend,
            ))

        trade_candidates = [r for r in multi_results if r.signal in ("BUY", "SELL") and r.confidence >= 0.4]
        state.multi_pair_results = multi_results

        if not trade_candidates:
            logger.info("No high-confidence trade candidates found.")
            state.working_memory.append({
                "step": state.harness.step_count, "node": "Strategist",
                "observation": "No actionable signals across top-10 coins"
            })
            return {"multi_pair_results": multi_results, "harness": state.harness,
                    "working_memory": state.working_memory, "next_node": "END",
                    "is_complete": True, "execution_receipt": "NO_ACTIONABLE_SIGNALS"}

        top = max(trade_candidates, key=lambda r: r.confidence)
        state.selected_pair = top.symbol

        raw_primary = await self.coingecko_mcp.fetch_market_snapshot(
            coin_id={v: k for k, v in SYMBOL_MAP.items()}.get(top.symbol, "bitcoin")
        )
        state.raw_market_snapshot = raw_primary
        state.optimized_context = compact_market_payload(raw_primary)
        skill_ctx = self.skill_memory.read_skill_context()

        system_prompt = (
            "You are a crypto trading strategist. Given market context, propose a trade.\n"
            f"Rules: max ${self.verifier.max_allocation_usd} per trade. "
            f"max slippage {self.verifier.max_slippage*100}%.\n"
            f"Market regime: {state.market_regime} ({state.regime_confidence}% confidence).\n"
            f"Liquidation bias: {state.liquidation_bias}. "
            f"Funding rate: {state.funding_rate:.6f}.\n"
            f"{skill_ctx[:300]}"
        )
        user_prompt = (
            f"Context:\n{state.optimized_context}\n\n"
            f"Signal: {top.signal} | Confidence: {top.confidence}\n"
            f"Trend: {top.trend} | 24h Volume: ${top.volume_24h:,.0f}\n\n"
            f"Respond with: SYMBOL, SIDE, QUANTITY, TARGET_PRICE, CONFIDENCE, REASONING"
        )

        llm_response = self.llm_router.generate(system_prompt, user_prompt)
        logger.info(f"Strategist LLM used: {llm_response.provider} ({llm_response.latency_ms}ms)")

        # The LLM's decision is authoritative. If it cannot produce a parseable
        # SIDE, the safe outcome is no trade — not a fallback to a synthetic
        # indicator signal.
        llm_side = self._parse_llm_side(llm_response.content)
        if llm_side is None or llm_side == "HOLD":
            state.working_memory.append({
                "step": state.harness.step_count, "node": "Strategist",
                "observation": "LLM returned no actionable SIDE — holding",
            })
            return {"multi_pair_results": multi_results, "harness": state.harness,
                    "working_memory": state.working_memory, "next_node": "END",
                    "is_complete": True, "execution_receipt": "NO_LLM_DECISION"}

        price = raw_primary.get("price_usd", 0.0)
        if price <= 0:
            return {"multi_pair_results": multi_results, "harness": state.harness,
                    "working_memory": state.working_memory, "next_node": "END",
                    "is_complete": True, "execution_receipt": "ABORTED: Invalid market price"}

        notional_usd = min(50.0, self.verifier.max_allocation_usd * 0.5)
        quantity = round(notional_usd / price, 6)

        trade = TradeOrderProposal(
            symbol=state.selected_pair, side=llm_side,
            quantity=quantity, target_price=price,
            confidence_score=top.confidence,
            reasoning=llm_response.content[:200],
        )
        state.proposed_order = trade
        state.working_memory.append({
            "step": state.harness.step_count, "node": "Strategist",
            "observation": f"Proposed {trade.side} {trade.quantity} {trade.symbol} @ ${trade.target_price:,.2f}"
        })

        return {"raw_market_snapshot": raw_primary, "optimized_context": state.optimized_context,
                "proposed_order": trade, "multi_pair_results": multi_results,
                "selected_pair": state.selected_pair, "working_memory": state.working_memory,
                "harness": state.harness, "next_node": "RiskManager"}

    # ──────────────────────────────────────────────
    # NODE 3: RiskManager — Deterministic risk gate
    # ──────────────────────────────────────────────
    async def risk_manager_agent(self, state: BotState) -> Dict[str, Any]:
        logger.info("[A2A NODE 3] RiskManager activated.")
        proposal = state.proposed_order
        if not proposal:
            return {"next_node": "END", "is_complete": True,
                    "execution_receipt": "ABORTED: No proposal"}

        price = state.raw_market_snapshot.get("price_usd", proposal.target_price)

        # Real account balance in live mode; a clearly-labelled simulation only
        # in paper/backtest. Never assume a fictitious $1000 in live trading.
        balance_info = await self.binance_mcp.fetch_available_balance_usd()
        if balance_info.get("status") != "SUCCESS":
            reason = balance_info.get("message", "unknown balance error")
            state.working_memory.append({
                "step": state.harness.step_count, "node": "RiskManager",
                "observation": f"REJECTED: balance unavailable: {reason}",
            })
            return {"risk_verdict": f"REJECTED: balance unavailable: {reason}",
                    "working_memory": state.working_memory, "next_node": "END",
                    "is_complete": True, "execution_receipt": f"RISK_REJECTED: balance unavailable: {reason}"}
        balance = float(balance_info["available_balance_usd"])

        if proposal.side == "EXECUTE_TRIANGULAR_ARBITRAGE" and state.triangular_opportunity:
            opp = state.triangular_opportunity
            approved, msg, params = self.verifier.verify_triangular_arbitrage_risk(
                triplet=opp.get("triplet", []),
                starting_capital_usd=opp.get("starting_usd", 30.0),
                expected_yield_usd=opp.get("expected_yield_usd", 0.0),
                profit_pct=opp.get("profit_pct", 0.0),
                available_balance_usd=balance,
            )
        else:
            approved, msg, params = self.verifier.verify_proposal(
                symbol=proposal.symbol, side=proposal.side,
                quantity=proposal.quantity, target_price=proposal.target_price,
                current_market_price=price, available_balance_usd=balance,
            )

        state.risk_verdict = msg
        state.risk_adjusted_params = params

        if not approved:
            logger.warning(f"RiskManager rejected: {msg}")
            state.working_memory.append({
                "step": state.harness.step_count, "node": "RiskManager",
                "observation": f"REJECTED: {msg}"
            })
            return {"risk_verdict": msg, "working_memory": state.working_memory,
                    "next_node": "END", "is_complete": True,
                    "execution_receipt": f"RISK_REJECTED: {msg}"}

        state.working_memory.append({
            "step": state.harness.step_count, "node": "RiskManager",
            "observation": msg
        })
        return {"risk_verdict": msg, "risk_adjusted_params": params,
                "working_memory": state.working_memory, "next_node": "x402Payer"}

    # ──────────────────────────────────────────────
    # NODE 4: x402Payer — Agentic Wallet micropayment
    # ──────────────────────────────────────────────
    async def x402_payer_agent(self, state: BotState) -> Dict[str, Any]:
        logger.info("[A2A NODE 4] x402Payer activated.")
        challenge = state.x402_challenge
        if not challenge:
            # No HTTP 402 challenge was received -> nothing to pay. Generating a
            # random invoice would be spending real USDC for no service.
            state.x402_paid = False
            state.x402_receipt = "SKIPPED_NO_CHALLENGE"
            state.working_memory.append({
                "step": state.harness.step_count, "node": "x402Payer",
                "observation": "x402: no 402 challenge received — payment skipped",
            })
            return {"x402_paid": False, "x402_receipt": state.x402_receipt,
                    "working_memory": state.working_memory, "next_node": "BinanceExec"}

        try:
            invoice = float(challenge.get("amount_usdc", 0.0))
        except (TypeError, ValueError):
            invoice = 0.0
        if invoice <= 0:
            state.x402_paid = False
            state.x402_receipt = "SKIPPED_INVALID_CHALLENGE"
            state.working_memory.append({
                "step": state.harness.step_count, "node": "x402Payer",
                "observation": "x402: malformed 402 challenge — payment skipped",
            })
            return {"x402_paid": False, "x402_receipt": state.x402_receipt,
                    "working_memory": state.working_memory, "next_node": "BinanceExec"}

        pay_result = await self.x402_client.process_x402_payment(invoice_amount_usdc=invoice)

        state.x402_paid = pay_result["status"] in ("PAID", "SIMULATED_X402_SETTLEMENT")
        state.x402_receipt = pay_result.get("status", "UNKNOWN")

        logger.info(f"x402 payment: {pay_result['status']} (${invoice:.4f} USDC)")
        state.working_memory.append({
            "step": state.harness.step_count, "node": "x402Payer",
            "observation": f"x402: {pay_result['status']} ${invoice:.4f} USDC"
        })
        return {"x402_paid": state.x402_paid, "x402_receipt": state.x402_receipt,
                "working_memory": state.working_memory, "next_node": "BinanceExec"}

    # ──────────────────────────────────────────────
    # NODE 5: BinanceExec — Order execution
    # ──────────────────────────────────────────────
    async def binance_exec_agent(self, state: BotState) -> Dict[str, Any]:
        logger.info("[A2A NODE 5] BinanceExec activated.")
        proposal = state.proposed_order
        if not proposal:
            return {"next_node": "END", "is_complete": True,
                    "execution_receipt": "ABORTED: No proposal"}

        if proposal.side == "EXECUTE_TRIANGULAR_ARBITRAGE" and state.triangular_opportunity:
            opp = state.triangular_opportunity
            receipt = await self.binance_mcp.execute_triangular_arbitrage_loop(
                triplet=opp.get("triplet", ["LTCUSDT", "LTCBTC", "BTCUSDT"]),
                allocation_usd=opp.get("starting_usd", 30.0),
                leg_params=opp,
            )
            order_id = receipt.get("order_id", "N/A")
            fill_price = opp.get("starting_usd", 30.0)
            if receipt.get("status") != "SUCCESS":
                reason = receipt.get("message") or receipt.get("error") or "unknown execution error"
                receipt_str = f"EXECUTION_FAILED: TRIANGULAR_ARB {reason}"
                state.working_memory.append({
                    "step": state.harness.step_count, "node": "BinanceExec",
                    "observation": receipt_str,
                })
                return {"next_node": "END", "is_complete": True,
                        "working_memory": state.working_memory,
                        "execution_receipt": receipt_str}
            receipt_str = f"TRIANGULAR_ARB_SUCCESS: Receipt={receipt.get('receipt_hash', 'N/A')} LoopID={order_id}"
            state.binance_order_id = order_id
            state.binance_fill_price = fill_price
            state.working_memory.append({
                "step": state.harness.step_count, "node": "BinanceExec",
                "observation": receipt_str
            })
            return {"binance_order_id": order_id, "binance_fill_price": fill_price,
                    "working_memory": state.working_memory, "next_node": "END",
                    "is_complete": True, "execution_receipt": receipt_str}

        qty = state.risk_adjusted_params.get("adjusted_quantity", proposal.quantity)
        receipt = await self.binance_mcp.execute_trade_order(
            symbol=proposal.symbol, side=proposal.side,
            quantity=qty, target_price=proposal.target_price,
        )

        # Authoritative gate: only a real SUCCESS receipt may be reported as a
        # filled order. API_ERROR / CONFIG_ERROR must never be labelled success.
        if receipt.get("status") != "SUCCESS":
            reason = receipt.get("message") or receipt.get("error") or "unknown execution error"
            receipt_str = f"EXECUTION_FAILED: {reason}"
            state.working_memory.append({
                "step": state.harness.step_count, "node": "BinanceExec",
                "observation": receipt_str,
            })
            logger.error(f"[A2A NODE 5] {receipt_str}")
            return {"next_node": "END", "is_complete": True,
                    "working_memory": state.working_memory,
                    "execution_receipt": receipt_str}

        order_id = receipt.get("order_id", "N/A")
        fill_price = receipt.get("executed_price", proposal.target_price)
        state.binance_order_id = order_id
        state.binance_fill_price = fill_price

        receipt_str = f"EXECUTION_SUCCESS: Receipt={receipt.get('receipt_hash', 'N/A')} OrderID={order_id}"
        state.working_memory.append({
            "step": state.harness.step_count, "node": "BinanceExec",
            "observation": receipt_str
        })

        return {"binance_order_id": order_id, "binance_fill_price": fill_price,
                "working_memory": state.working_memory, "next_node": "END",
                "is_complete": True, "execution_receipt": receipt_str}

