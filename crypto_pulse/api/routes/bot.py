"""Bot control and configuration endpoints."""

import logging
from typing import Optional
from fastapi import APIRouter, HTTPException, Body, Depends
from crypto_pulse.config.settings import settings
from crypto_pulse.api.middleware.auth import require_api_key
from crypto_pulse.api.middleware.rls_auth import optional_user

logger = logging.getLogger(__name__)
router = APIRouter(tags=["bot"])

# In-memory singleton — reused across calls so state persists
_bot_instance = None


def get_bot():
    global _bot_instance
    if _bot_instance is None:
        from crypto_pulse.bot import CryptoPulseBot
        _bot_instance = CryptoPulseBot()
    return _bot_instance


@router.get("/bot/status")
async def bot_status():
    return {
        "mode": settings.mode,
        "default_symbol": settings.default_symbol,
        "max_allocation_usd": settings.max_trade_allocation_usd,
        "max_slippage": settings.max_slippage,
        "multi_pair_scan": settings.multi_pair_scan,
        "websocket_enabled": settings.websocket_enabled,
        "x402_enabled": settings.x402_enabled,
    }


@router.get("/bot/config")
async def bot_config():
    return {
        "mode": settings.mode,
        "default_symbol": settings.default_symbol,
        "max_trade_allocation_usd": settings.max_trade_allocation_usd,
        "max_slippage": settings.max_slippage,
        "max_swarm_steps": settings.max_swarm_steps,
        "multi_pair_scan": settings.multi_pair_scan,
        "top_n_pairs": settings.top_n_pairs,
        "websocket_enabled": settings.websocket_enabled,
        "websocket_pairs": settings.websocket_pairs,
        "x402_enabled": settings.x402_enabled,
        "x402_max_payment_usdc": settings.x402_max_payment_usdc,
        "llm_primary_model": settings.llm_primary_model,
        "llm_fallback_model": settings.llm_fallback_model,
    }


@router.post("/bot/run", dependencies=[Depends(require_api_key)])
async def run_bot(
    symbol: str = Body(default="BTCUSDT"),
    mode: Optional[str] = Body(default=None),
    confirm_live: bool = Body(default=False),
    _user: dict = Depends(optional_user),
):
    """Run one swarm iteration.

    The execution mode is server-controlled. A request may only run the mode
    the deployment is configured for; anything else is rejected. Live mode
    additionally requires an admin token *and* explicit ``confirm_live=true``,
    so a browser cannot flip a paper deployment into real trading.
    """
    requested = (mode or settings.mode).lower()
    if requested not in ("paper", "backtest", "live"):
        raise HTTPException(status_code=400, detail=f"Unknown mode: {requested}")
    if requested != settings.mode:
        raise HTTPException(
            status_code=403,
            detail=f"Mode override denied: server is configured for '{settings.mode}'",
        )
    if requested == "live":
        if (_user or {}).get("role") != "admin" or not confirm_live:
            raise HTTPException(
                status_code=403,
                detail="Live execution requires an admin token and confirm_live=true",
            )

    from crypto_pulse.bot import CryptoPulseBot
    bot = CryptoPulseBot(mode=requested, symbol=symbol)
    try:
        result = await bot.run_single_iteration()
        return {
            "status": "completed",
            "symbol": symbol,
            "mode": requested,
            "receipt": result.get("execution_receipt", "COMPLETED"),
            "regime": result.get("market_regime", "unknown"),
            "working_memory_count": len(result.get("working_memory", [])),
        }
    except Exception as e:
        logger.error(f"Bot run failed: {e}")
        raise HTTPException(status_code=500, detail=f"Bot execution error: {e}")
