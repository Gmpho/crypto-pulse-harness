"""Paper Lab admin endpoints — isolated sandbox, never touches the live pipeline.

Only registered by api/server.py when PAPER_LAB_ENABLED=true (see server.py).
"""

import logging
from typing import Optional

from fastapi import APIRouter, Body, Depends, Query

from crypto_pulse.config.settings import settings
from crypto_pulse.api.middleware.auth import require_api_key

logger = logging.getLogger(__name__)
router = APIRouter(tags=["lab"])

_trader = None
_runner = None


def get_trader():
    global _trader
    if _trader is None:
        from crypto_pulse.lab.paper_trader import LabPaperTrader

        _trader = LabPaperTrader(
            starting_balance_usd=settings.paper_starting_balance_usd,
            fee_pct=settings.paper_fee_pct,
            min_notional_usd=settings.paper_min_notional_usd,
            state_file=settings.paper_lab_state_file,
        )
    return _trader


def get_runner():
    global _runner
    if _runner is None:
        from crypto_pulse.mcp.coingecko_server import CoinGeckoMCPServer
        from crypto_pulse.lab.lab_runner import LabRunner

        _runner = LabRunner(get_trader(), CoinGeckoMCPServer(api_key=settings.coingecko_api_key))
    return _runner


@router.get("/lab/status")
async def lab_status():
    summary = get_trader().get_portfolio_summary({})
    return {
        "enabled": settings.paper_lab_enabled,
        "isolated": True,
        "hunting_mode": True,
        "account": summary,
    }


@router.get("/lab/strategies")
async def lab_strategies():
    from crypto_pulse.lab.registry import STRATEGY_META

    return {"strategies": STRATEGY_META}


@router.post("/lab/run", dependencies=[Depends(require_api_key)])
async def lab_run(
    coin_id: str = Body(default="bitcoin"),
    strategy_id: str = Body(default="ma_crossover"),
    allocation_pct: float = Body(default=0.25, gt=0.0, le=1.0),
):
    return await get_runner().run_iteration(
        coin_id=coin_id,
        strategy_id=strategy_id,
        allocation_pct=allocation_pct,
    )


@router.post("/lab/reset", dependencies=[Depends(require_api_key)])
async def lab_reset():
    return {"status": "SUCCESS", "account": get_trader().reset()}


@router.get("/lab/history", dependencies=[Depends(require_api_key)])
async def lab_history(limit: int = Query(default=50, ge=1, le=500)):
    trader = get_trader()
    return {"trades": trader.trade_history[-limit:], "count": min(limit, len(trader.trade_history))}
