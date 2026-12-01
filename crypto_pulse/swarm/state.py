"""Pydantic v2 State Schema for 5-Node A2A Swarm Orchestration."""

from typing import Dict, Any, List, Optional, Literal
from pydantic import BaseModel, Field
from crypto_pulse.devops.harness import LoopHarness


class TradeOrderProposal(BaseModel):
    """Structured trade proposal passed between swarm agents."""

    symbol: str = Field(default="BTCUSDT", description="Target trading pair")
    side: str = Field(default="BUY", description="BUY, SELL, or HOLD")
    quantity: float = Field(default=0.002, description="Proposed asset quantity")
    target_price: float = Field(default=0.0, description="Target execution price")
    confidence_score: float = Field(default=0.0, description="Alpha confidence 0.0 - 1.0")
    reasoning: str = Field(default="", description="Strategy evaluation rationale")


class MultiPairScanResult(BaseModel):
    """Result from scanning multiple cryptocurrency pairs."""

    symbol: str = Field(default="BTCUSDT")
    price_usd: float = Field(default=0.0)
    signal: str = Field(default="HOLD")
    confidence: float = Field(default=0.0)
    volume_24h: float = Field(default=0.0)
    trend: str = Field(default="NEUTRAL")


class BotState(BaseModel):
    """Global state schema traversing the 5-node LangGraph agentic swarm.

    Topology: RegimeFilter → Strategist → RiskManager → x402Payer → BinanceExec
    """

    task: str = Field(default="Analyze market and manage trades")
    symbol: str = Field(default="BTCUSDT")
    raw_market_snapshot: Dict[str, Any] = Field(default_factory=dict)
    optimized_context: str = Field(default="", description="Compacted markdown context")
    proposed_order: Optional[TradeOrderProposal] = Field(default=None)
    working_memory: List[Dict[str, Any]] = Field(default_factory=list)
    harness: LoopHarness = Field(default_factory=LoopHarness)
    next_node: str = Field(default="RegimeFilter")
    is_complete: bool = Field(default=False)
    execution_receipt: str = Field(default="", description="Final verification receipt")

    # 5-Node Pipeline Fields
    market_regime: str = Field(default="unknown", description="bull, bear, or chop")
    regime_confidence: float = Field(default=0.0)
    regime_action: str = Field(default="neutral", description="long_bias, short_bias, neutral")
    multi_pair_results: List[MultiPairScanResult] = Field(default_factory=list)
    selected_pair: str = Field(default="BTCUSDT")
    funding_rate: float = Field(default=0.0)
    open_interest_usd: float = Field(default=0.0)
    liquidation_bias: str = Field(default="NEUTRAL")
    x402_paid: bool = Field(default=False)
    x402_receipt: str = Field(default="")
    x402_challenge: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Real HTTP 402 challenge to settle; None means no payment is due",
    )
    risk_verdict: str = Field(default="")
    risk_adjusted_params: Dict[str, Any] = Field(default_factory=dict)
    binance_order_id: str = Field(default="")
    binance_fill_price: float = Field(default=0.0)
    error_message: str = Field(default="")
    triangular_opportunity: Optional[Dict[str, Any]] = Field(default=None, description="Intra-exchange triangular arbitrage scan result")

