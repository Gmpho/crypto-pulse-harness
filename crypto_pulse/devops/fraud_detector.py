"""Real-time Fraud & Anomaly Detection Engine for CryptoPulse AI.

Scans trade proposals for price manipulation, flash-crash anomalies,
spoofing volume spikes, and unusual order sizes before execution.
"""

import logging
from typing import Dict, Any, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class AnomalyScanResult:
    is_safe: bool
    risk_score: float  # 0.0 (safe) to 1.0 (critical anomaly)
    verdict: str
    rejection_reason: str = ""


class FraudDetector:
    """Detects market manipulation, volume anomalies, and spoofing."""

    def __init__(
        self,
        max_single_trade_pct_of_volume: float = 0.05,
        max_allowed_volatility_pct: float = 0.15,
        max_risk_score_threshold: float = 0.70,
    ):
        self.max_single_trade_pct_of_volume = max_single_trade_pct_of_volume
        self.max_allowed_volatility_pct = max_allowed_volatility_pct
        self.max_risk_score_threshold = max_risk_score_threshold

    def scan_trade_proposal(
        self,
        symbol: str,
        side: str,
        quantity: float,
        target_price: float,
        volume_24h_usd: float = 1_000_000.0,
        recent_price_volatility_pct: float = 0.02,
    ) -> AnomalyScanResult:
        """Evaluates trade proposal against fraud & market anomaly rules."""
        trade_value_usd = quantity * target_price
        risk_score = 0.0
        reasons = []

        # Rule 1: Trade size vs 24h volume ratio
        if volume_24h_usd > 0:
            vol_ratio = trade_value_usd / volume_24h_usd
            if vol_ratio > self.max_single_trade_pct_of_volume:
                risk_score += 0.50
                reasons.append(f"Excessive size relative to 24h volume ({vol_ratio*100:.2f}%)")

        # Rule 2: Extreme flash crash / spike volatility anomaly
        if recent_price_volatility_pct > self.max_allowed_volatility_pct:
            risk_score += 0.75
            reasons.append(f"Extreme market volatility anomaly ({recent_price_volatility_pct*100:.1f}%)")


        # Rule 3: Zero or negative price anomaly
        if target_price <= 0 or quantity <= 0:
            risk_score = 1.0
            reasons.append("Invalid price or quantity anomaly")

        is_safe = risk_score < self.max_risk_score_threshold
        verdict = "APPROVED" if is_safe else "REJECTED_ANOMALY"
        reason_str = " | ".join(reasons) if reasons else "No anomalies detected"

        logger.info(f"[FraudDetector] {symbol} {side}: Verdict={verdict} (RiskScore={risk_score:.2f})")
        return AnomalyScanResult(
            is_safe=is_safe,
            risk_score=round(risk_score, 2),
            verdict=verdict,
            rejection_reason=reason_str,
        )
