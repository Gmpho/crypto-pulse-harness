"""System endpoints — Market Shield, Whale Tracker, Command Queue, Trade Guard."""

import time
import logging
from fastapi import APIRouter, Query
from crypto_pulse.devops.bear_shield import BearMarketShield, RegimeStance
from crypto_pulse.devops.whale_watch import WhaleWatchEngine, WhaleTransfer, TransferDirection
from crypto_pulse.devops.priority_queue import InMemoryTaskQueue, Task, Priority
from crypto_pulse.devops.verifier import RiskVerifier

logger = logging.getLogger(__name__)
router = APIRouter(tags=["system"])

shield = BearMarketShield()
whale_engine = WhaleWatchEngine()
task_queue = InMemoryTaskQueue()
risk_verifier = RiskVerifier()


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
            {
                "tx_hash": t.tx_hash,
                "token_symbol": t.token_symbol,
                "value_usd": t.value_usd,
                "from_label": t.from_label,
                "to_label": t.to_label,
                "direction": t.direction.value,
                "chain": t.chain,
                "timestamp": t.timestamp,
            }
            for t in transfers
        ],
    }


@router.get("/system/whale-tracker/transfers")
async def get_whale_transfers(limit: int = Query(default=20, le=100)):
    transfers = whale_engine.get_recent_transfers(limit=limit)
    return {
        "transfers": [
            {
                "tx_hash": t.tx_hash,
                "token_symbol": t.token_symbol,
                "value_usd": t.value_usd,
                "from_label": t.from_label,
                "to_label": t.to_label,
                "direction": t.direction.value,
                "chain": t.chain,
                "timestamp": t.timestamp,
            }
            for t in transfers
        ],
        "count": len(transfers),
    }


# ── Command Queue ──

@router.get("/system/command-queue")
async def get_queue_status():
    return {
        "critical_depth": len(task_queue._critical),
        "trading_depth": len(task_queue._trading),
        "routine_depth": len(task_queue._routine),
        "total_completed": len(task_queue._completed),
        "recent_events": [
            {
                "event_type": e.event_type,
                "data": e.data,
                "timestamp": e.timestamp,
            }
            for e in task_queue._events[-15:]
        ],
    }


@router.post("/system/command-queue/enqueue")
async def enqueue_task(handler: str, priority: str = "routine", payload: dict = {}):
    p = Priority(priority) if priority in {"critical", "trading", "routine"} else Priority.ROUTINE
    task = Task(handler=handler, payload=payload, priority=p)
    task_id = await task_queue.enqueue(task)
    return {"status": "ok", "task_id": task_id, "priority": p.value}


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
