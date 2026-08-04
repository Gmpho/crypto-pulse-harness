"""WhaleWatch — On-chain whale movement tracking and pressure scoring engine."""

import json
import logging
import os
import threading
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

logger = logging.getLogger(__name__)

_TRANSFER_LOCK = threading.Lock()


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

    @property
    def rank(self) -> int:
        return {
            WhaleAlertSeverity.LOW: 0,
            WhaleAlertSeverity.MEDIUM: 1,
            WhaleAlertSeverity.HIGH: 2,
            WhaleAlertSeverity.CRITICAL: 3,
        }[self]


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
        min_whale_usd: float = 25_000.0,
        exchange_inflow_weight: float = -0.6,
        exchange_outflow_weight: float = 0.5,
        wall_support_weight: float = 0.3,
        wall_resistance_weight: float = -0.3,
        persist_path: Optional[str] = None,
    ):
        self.min_whale_usd = min_whale_usd
        self.exchange_inflow_weight = exchange_inflow_weight
        self.exchange_outflow_weight = exchange_outflow_weight
        self.wall_support_weight = wall_support_weight
        self.wall_resistance_weight = wall_resistance_weight
        self._transfers: list[WhaleTransfer] = []
        self._walls: list[OrderBookWall] = []
        self._current_score = PressureScore()
        self._persist_path = persist_path or os.path.join(
            os.getcwd(), "hummingbot_files", "hummingbot_logs", "whale_transfers.jsonl"
        )
        self._load_persisted()

    # ── Persistence ──
    # Whale transfers survive API restarts via a JSONL file on the shared logs
    # volume (same directory as the profit ledger), so the dashboard doesn't
    # reset to an empty state every time the server comes back up.

    def _load_persisted(self):
        if not self._persist_path or not os.path.exists(self._persist_path):
            return
        try:
            with open(self._persist_path) as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        d = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    try:
                        self._transfers.append(WhaleTransfer(
                            tx_hash=d["tx_hash"],
                            token_symbol=d["token_symbol"],
                            token_address=d.get("token_address", ""),
                            value_usd=float(d["value_usd"]),
                            from_label=d.get("from_label", ""),
                            to_label=d.get("to_label", ""),
                            direction=TransferDirection(d["direction"]),
                            timestamp=float(d["timestamp"]),
                            chain=d.get("chain", "ethereum"),
                        ))
                    except Exception:
                        continue
            logger.info(f"WhaleWatch loaded {len(self._transfers)} persisted transfers")
        except Exception as e:
            logger.warning(f"Could not load persisted whale transfers: {e}")

    def _persist_transfer(self, transfer: WhaleTransfer):
        if not self._persist_path:
            return
        try:
            os.makedirs(os.path.dirname(self._persist_path), exist_ok=True)
            with _TRANSFER_LOCK, open(self._persist_path, "a") as f:
                f.write(json.dumps({
                    "tx_hash": transfer.tx_hash,
                    "token_symbol": transfer.token_symbol,
                    "token_address": transfer.token_address,
                    "value_usd": transfer.value_usd,
                    "from_label": transfer.from_label,
                    "to_label": transfer.to_label,
                    "direction": transfer.direction.value,
                    "timestamp": transfer.timestamp,
                    "chain": transfer.chain,
                }) + "\n")
        except Exception as e:
            logger.warning(f"Could not persist whale transfer: {e}")

    def ingest_transfer(self, transfer: WhaleTransfer) -> Optional[WhaleAlertSeverity]:
        if transfer.value_usd < self.min_whale_usd:
            return None

        self._transfers.append(transfer)
        self._persist_transfer(transfer)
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

    def get_alerts(self, limit: int = 20, min_severity: WhaleAlertSeverity = WhaleAlertSeverity.HIGH) -> list[tuple[WhaleTransfer, WhaleAlertSeverity]]:
        """Return recent transfers at/above the given severity, newest first."""
        alerts = []
        for t in sorted(self._transfers, key=lambda t: t.timestamp, reverse=True):
            sev = self._classify_severity(t)
            if sev.rank >= min_severity.rank:
                alerts.append((t, sev))
                if len(alerts) >= limit:
                    break
        return alerts

    def tune(self, min_whale_usd: Optional[float] = None,
             exchange_inflow_weight: Optional[float] = None,
             exchange_outflow_weight: Optional[float] = None,
             wall_support_weight: Optional[float] = None,
             wall_resistance_weight: Optional[float] = None) -> dict:
        """Live-tune scoring parameters and recalculate pressure immediately."""
        if min_whale_usd is not None and min_whale_usd > 0:
            self.min_whale_usd = float(min_whale_usd)
        if exchange_inflow_weight is not None:
            self.exchange_inflow_weight = float(exchange_inflow_weight)
        if exchange_outflow_weight is not None:
            self.exchange_outflow_weight = float(exchange_outflow_weight)
        if wall_support_weight is not None:
            self.wall_support_weight = float(wall_support_weight)
        if wall_resistance_weight is not None:
            self.wall_resistance_weight = float(wall_resistance_weight)
        self._recalculate()
        return self.tuning_config()

    def tuning_config(self) -> dict:
        return {
            "min_whale_usd": self.min_whale_usd,
            "exchange_inflow_weight": self.exchange_inflow_weight,
            "exchange_outflow_weight": self.exchange_outflow_weight,
            "wall_support_weight": self.wall_support_weight,
            "wall_resistance_weight": self.wall_resistance_weight,
            "alert_severity_threshold_usd": 1_000_000.0,
        }

    def clear_old_data(self, max_age_seconds: float = 86400.0):
        now = time.time()
        cutoff = now - max_age_seconds
        self._transfers = [t for t in self._transfers if t.timestamp > cutoff]
        self._walls = [w for w in self._walls if hasattr(w, 'timestamp') and getattr(w, 'timestamp', now) > cutoff]

    def _recalculate(self):
        inflow = sum(t.value_usd for t in self._transfers if t.direction == TransferDirection.EXCHANGE_INFLOW)
        outflow = sum(t.value_usd for t in self._transfers if t.direction == TransferDirection.EXCHANGE_OUTFLOW)

        wall_support = sum(w.size_usd for w in self._walls if w.side == "bid")
        wall_resist = sum(w.size_usd for w in self._walls if w.side == "ask")

        # Weighted buy/sell pressure contributions. Buy-side pressure comes from
        # exchange outflows (whales withdrawing) and bid walls; sell-side from
        # exchange inflows and ask walls.
        buy_w = outflow * self.exchange_outflow_weight + wall_support * self.wall_support_weight
        sell_w = inflow * abs(self.exchange_inflow_weight) + wall_resist * abs(self.wall_resistance_weight)

        total_weight = buy_w + sell_w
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

        score = buy_w / total_weight
        self._current_score = PressureScore(
            score=round(score, 4),
            buy_pressure=round(score, 4),
            sell_pressure=round(1 - score, 4),
            whale_count_24h=len(self._transfers),
            wall_depth_support=wall_support,
            wall_depth_resistance=wall_resist,
            signal=self._classify_signal(score),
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
        """Classify the 0.0–1.0 buy-share score into a human label.

        score = buy-side weight / total pressure. 0.0 = all sell, 0.5 = balanced,
        1.0 = all buy.
        """
        if score >= 0.71:
            return "extreme_buy"
        if score >= 0.58:
            return "strong_buy"
        if score > 0.50:
            return "mild_buy"
        if score <= 0.29:
            return "extreme_sell"
        if score <= 0.42:
            return "strong_sell"
        if score < 0.50:
            return "mild_sell"
        return "neutral"
