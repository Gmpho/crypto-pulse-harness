"""System endpoints — Market Shield, Whale Tracker, Command Queue, Trade Guard."""

import asyncio
import time
import logging
from typing import Optional
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from crypto_pulse.devops.bear_shield import BearMarketShield, RegimeStance
from crypto_pulse.devops.whale_watch import WhaleWatchEngine, WhaleTransfer, TransferDirection
from crypto_pulse.devops.whale_feed import WhaleFeedService
from crypto_pulse.devops.priority_queue import InMemoryTaskQueue, Task, Priority, StreamEvent
from crypto_pulse.devops.verifier import RiskVerifier

logger = logging.getLogger(__name__)
router = APIRouter(tags=["system"])

shield = BearMarketShield()
whale_engine = WhaleWatchEngine()
whale_feed = WhaleFeedService(whale_engine)
task_queue = InMemoryTaskQueue()
risk_verifier = RiskVerifier()

# Redis-backed queue backend, tried lazily on first use so the API still boots
# (and the in-memory fallback still works) when Redis is down. Once a backend
# is chosen it is cached for the process lifetime.
_QUEUE_BACKEND = None
_QUEUE_BACKEND_LOCK = asyncio.Lock()


async def _get_queue_backend():
    """Return the active queue backend — Redis when reachable, else in-memory."""
    global _QUEUE_BACKEND
    if _QUEUE_BACKEND is not None:
        return _QUEUE_BACKEND
    async with _QUEUE_BACKEND_LOCK:
        if _QUEUE_BACKEND is not None:
            return _QUEUE_BACKEND
        try:
            from crypto_pulse.devops.redis_queue import RedisTaskQueue
            redis_queue = RedisTaskQueue()
            await asyncio.wait_for(redis_queue._redis.ping(), timeout=2)
            _QUEUE_BACKEND = redis_queue
            logger.info("Command Queue backend: Redis")
            return _QUEUE_BACKEND
        except Exception as e:
            logger.warning(f"Redis unavailable, using in-memory command queue: {e}")
            _QUEUE_BACKEND = InMemoryTaskQueue()
            return _QUEUE_BACKEND


# ── Market Shield ──

@router.get("/system/shield")
async def get_shield_status():
    return {
        "active": shield.status.active,
        "stance": shield.status.stance.value,
        "confidence": shield.status.confidence,
        "reason": shield.status.reason,
        "halted_buy_orders": shield.status.halted_buy_orders,
        "halted_strategies": shield.status.halted_strategies,
        "drawdown_threshold_pct": shield.drawdown_threshold_pct,
        "volatility_threshold_pct": shield.volatility_spike_threshold_pct,
        "max_sequential_drops": shield.max_sequential_drops,
    }


@router.post("/system/shield/reset")
async def reset_shield():
    shield.reset()
    return {"status": "ok", "message": "Shield reset"}


# ── Whale Tracker ──

def _transfer_to_dict(t: WhaleTransfer, severity: str = "") -> dict:
    return {
        "tx_hash": t.tx_hash,
        "token_symbol": t.token_symbol,
        "value_usd": t.value_usd,
        "from_label": t.from_label,
        "to_label": t.to_label,
        "direction": t.direction.value,
        "chain": t.chain,
        "timestamp": t.timestamp,
        "severity": severity,
    }


@router.get("/system/whale-tracker")
async def get_whale_status():
    score = whale_engine.get_pressure_score()
    transfers = whale_engine.get_recent_transfers(limit=10)
    return {
        "pressure_score": {
            "score": score.score,
            "buy_pressure": score.buy_pressure,
            "sell_pressure": score.sell_pressure,
            "whale_count_24h": score.whale_count_24h,
            "signal": score.signal,
        },
        "recent_transfers": [
            _transfer_to_dict(t, whale_engine._classify_severity(t).value)
            for t in transfers
        ],
        "tuning": whale_engine.tuning_config(),
    }


@router.get("/system/whale-tracker/transfers")
async def get_whale_transfers(limit: int = Query(default=20, le=100)):
    transfers = whale_engine.get_recent_transfers(limit=limit)
    return {
        "transfers": [
            _transfer_to_dict(t, whale_engine._classify_severity(t).value)
            for t in transfers
        ],
        "count": len(transfers),
    }


@router.get("/system/whale-tracker/alerts")
async def get_whale_alerts(limit: int = Query(default=20, le=100)):
    """Whale alerts — transfers at/above HIGH severity (>= $1M)."""
    alerts = whale_engine.get_alerts(limit=limit)
    return {
        "alerts": [
            {**_transfer_to_dict(t, sev.value), "severity": sev.value}
            for t, sev in alerts
        ],
        "count": len(alerts),
    }


class WhaleTuneInput(BaseModel):
    min_whale_usd: Optional[float] = Field(default=None, ge=0)
    exchange_inflow_weight: Optional[float] = Field(default=None)
    exchange_outflow_weight: Optional[float] = Field(default=None)
    wall_support_weight: Optional[float] = Field(default=None)
    wall_resistance_weight: Optional[float] = Field(default=None)


@router.post("/system/whale-tracker/tune")
async def tune_whale_tracker(body: WhaleTuneInput):
    """Live-tune whale scoring parameters (persists for the process lifetime)."""
    config = whale_engine.tune(
        min_whale_usd=body.min_whale_usd,
        exchange_inflow_weight=body.exchange_inflow_weight,
        exchange_outflow_weight=body.exchange_outflow_weight,
        wall_support_weight=body.wall_support_weight,
        wall_resistance_weight=body.wall_resistance_weight,
    )
    return {"status": "ok", "tuning": config}


# ── Command Queue ──

@router.get("/system/command-queue")
async def get_queue_status():
    backend = await _get_queue_backend()
    depth = await backend.queue_depth()
    events = await backend.read_events(count=15)
    return {
        "backend": type(backend).__name__,
        "critical_depth": depth.get("critical", 0),
        "trading_depth": depth.get("trading", 0),
        "routine_depth": depth.get("routine", 0),
        "total_completed": 0,
        "recent_events": [
            {
                "event_type": e.event_type,
                "data": e.data,
                "timestamp": getattr(e, "timestamp", time.time()),
            }
            for e in events
        ],
    }


@router.post("/system/command-queue/enqueue")
async def enqueue_task(handler: str, priority: str = "routine", payload: dict = {}):
    p = Priority(priority) if priority in {"critical", "trading", "routine"} else Priority.ROUTINE
    task = Task(handler=handler, payload=payload, priority=p)
    backend = await _get_queue_backend()
    task_id = await backend.enqueue(task)
    await backend.publish_event(StreamEvent("task_enqueued", {"task_id": task_id, "handler": handler}))
    return {"status": "ok", "task_id": task_id, "priority": p.value, "backend": type(backend).__name__}


# ── Trade Guard ──

@router.get("/system/trade-guard")
async def get_trade_guard_status():
    return {
        "max_allocation_usd": risk_verifier.max_allocation_usd,
        "max_slippage": risk_verifier.max_slippage,
        "max_portfolio_drawdown": risk_verifier.max_portfolio_drawdown,
    }


@router.post("/system/trade-guard/verify")
async def verify_trade(symbol: str, side: str, quantity: float, target_price: float,
                       current_market_price: float, available_balance_usd: float):
    approved, message, params = risk_verifier.verify_proposal(
        symbol, side, quantity, target_price, current_market_price, available_balance_usd,
    )
    return {"approved": approved, "message": message, "params": params}
