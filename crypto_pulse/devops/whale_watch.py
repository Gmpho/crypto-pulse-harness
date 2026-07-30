"""WhaleWatch — On-chain whale movement tracking and pressure scoring engine."""

import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

logger = logging.getLogger(__name__)


class TransferDirection(Enum):
    EXCHANGE_INFLOW = "exchange_inflow"
    EXCHANGE_OUTFLOW = "exchange_outflow"
    OTC_SHUFFLE = "otc_shuffle"
    UNKNOWN = "unknown"


class WhaleAlertSeverity(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class WhaleTransfer:
    tx_hash: str
    token_symbol: str
    token_address: str
    value_usd: float
    from_label: str
    to_label: str
    direction: TransferDirection
    timestamp: float = 0.0
    chain: str = "ethereum"

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = time.time()


@dataclass
class OrderBookWall:
    exchange: str
    symbol: str
    side: str
    price: float
    size_usd: float
    source: str = "depth_stream"


@dataclass
class PressureScore:
    score: float = 0.0
    buy_pressure: float = 0.0
    sell_pressure: float = 0.0
    whale_count_24h: int = 0
    wall_depth_support: float = 0.0
    wall_depth_resistance: float = 0.0
    signal: str = "neutral"


class WhaleWatchEngine:
    """Tracks whale wallet activity and order book walls to produce a
    real-time Buy/Sell Pressure Score (0.0–1.0).

    Score interpretation:
        0.00–0.30: Neutral / low activity
        0.31–0.50: Mild accumulation or distribution
        0.51–0.70: Strong signal
        0.71–1.00: Extreme — high probability of significant move
    """

    def __init__(
        self,
        min_whale_usd: float = 100_000.0,
        exchange_inflow_weight: float = -0.6,
        exchange_outflow_weight: float = 0.5,
        wall_support_weight: float = 0.3,
        wall_resistance_weight: float = -0.3,
    ):
        self.min_whale_usd = min_whale_usd
        self.exchange_inflow_weight = exchange_inflow_weight
        self.exchange_outflow_weight = exchange_outflow_weight
        self.wall_support_weight = wall_support_weight
        self.wall_resistance_weight = wall_resistance_weight
        self._transfers: list[WhaleTransfer] = []
        self._walls: list[OrderBookWall] = []
        self._current_score = PressureScore()

    def ingest_transfer(self, transfer: WhaleTransfer) -> Optional[WhaleAlertSeverity]:
        if transfer.value_usd < self.min_whale_usd:
            return None

        self._transfers.append(transfer)
        severity = self._classify_severity(transfer)
        logger.info(
            f"Whale transfer: {transfer.value_usd:,.0f} USDT {transfer.direction.value} "
            f"({transfer.token_symbol}) — severity: {severity.value}"
        )
        self._recalculate()
        return severity

    def ingest_wall(self, wall: OrderBookWall):
        self._walls.append(wall)
        if len(self._walls) > 100:
            self._walls.pop(0)
        self._recalculate()

    def get_pressure_score(self) -> PressureScore:
        return self._current_score

    def get_recent_transfers(self, limit: int = 20) -> list[WhaleTransfer]:
        return sorted(self._transfers, key=lambda t: t.timestamp, reverse=True)[:limit]

    def clear_old_data(self, max_age_seconds: float = 86400.0):
        now = time.time()
        cutoff = now - max_age_seconds
        self._transfers = [t for t in self._transfers if t.timestamp > cutoff]
        self._walls = [w for w in self._walls if hasattr(w, 'timestamp') and getattr(w, 'timestamp', now) > cutoff]

    def _recalculate(self):
        inflow = sum(t.value_usd for t in self._transfers if t.direction == TransferDirection.EXCHANGE_INFLOW)
        outflow = sum(t.value_usd for t in self._transfers if t.direction == TransferDirection.EXCHANGE_OUTFLOW)
        transfer_total = inflow + outflow

        buy = outflow * self.exchange_outflow_weight
        sell = inflow * self.exchange_inflow_weight

        wall_support = sum(w.size_usd for w in self._walls if w.side == "bid")
        wall_resist = sum(w.size_usd for w in self._walls if w.side == "ask")

        wall_buy = wall_support * self.wall_support_weight
        wall_sell = wall_resist * self.wall_resistance_weight

        raw = buy + sell + wall_buy + wall_sell
        total_weight = transfer_total + wall_support + wall_resist
        if total_weight == 0:
            self._current_score = PressureScore(
                score=0.0,
                buy_pressure=0.0,
                sell_pressure=0.0,
                whale_count_24h=len(self._transfers),
                wall_depth_support=wall_support,
                wall_depth_resistance=wall_resist,
                signal="neutral",
            )
            return

        normalized = max(0.0, min(1.0, (raw + abs(min(0, raw))) / total_weight))

        self._current_score = PressureScore(
            score=round(normalized, 4),
            buy_pressure=round(buy / (total_weight + 1), 4),
            sell_pressure=round(abs(sell) / (total_weight + 1), 4),
            whale_count_24h=len(self._transfers),
            wall_depth_support=wall_support,
            wall_depth_resistance=wall_resist,
            signal=self._classify_signal(normalized),
        )

    def _classify_severity(self, transfer: WhaleTransfer) -> WhaleAlertSeverity:
        if transfer.value_usd >= 10_000_000:
            return WhaleAlertSeverity.CRITICAL
        if transfer.value_usd >= 1_000_000:
            return WhaleAlertSeverity.HIGH
        if transfer.value_usd >= 500_000:
            return WhaleAlertSeverity.MEDIUM
        return WhaleAlertSeverity.LOW

    @staticmethod
    def _classify_signal(score: float) -> str:
        if score >= 0.71:
            return "extreme_buy"
        if score >= 0.51:
            return "strong_buy"
        if score >= 0.31:
            return "mild_buy"
        if score <= 0.15:
            return "extreme_sell"
        if score <= 0.25:
            return "strong_sell"
        if score <= 0.30:
            return "mild_sell"
        return "neutral"
