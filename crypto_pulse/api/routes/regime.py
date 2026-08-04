"""Market regime intelligence endpoints."""

import asyncio
import logging
from fastapi import APIRouter, HTTPException
from crypto_pulse.mcp.regime_server import RegimeMCPServer
from crypto_pulse.config.settings import settings
from crypto_pulse.api.routes.market import TOP_COINS, _fetch_coin_snapshot
from crypto_pulse.mcp.coingecko_server import CoinGeckoMCPServer

logger = logging.getLogger(__name__)
router = APIRouter(tags=["regime"])

_BREADTH_CACHE: dict = {}


async def _compute_market_breadth() -> dict:
    """Compute multi-coin market breadth from real CoinGecko snapshots.

    Used to enrich the single-coin Regime API signal with sentiment across
    the full watchlist (avg change, gainers/losers breadth, dispersion).
    """
    cached = _BREADTH_CACHE.get("b")
    if cached and (asyncio.get_event_loop().time() - cached[0]) < 20:
        return cached[1]

    cg = CoinGeckoMCPServer(api_key=settings.coingecko_api_key)
    snap_items = await asyncio.gather(*(_fetch_coin_snapshot(cg, c) for c in TOP_COINS))
    snapshots = [s for _, s in snap_items if s.get("status") in ("SUCCESS", "STALE")]

    if not snapshots:
        return {"available": False}

    changes = [float(s.get("24h_change_pct", 0) or 0) for s in snapshots]
    gainers = sum(1 for c in changes if c > 0)
    losers = sum(1 for c in changes if c < 0)
    total = len(changes)
    avg = sum(changes) / total if total else 0.0
    spread = (max(changes) - min(changes)) if changes else 0.0

    result = {
        "available": True,
        "coin_count": total,
        "avg_change_24h_pct": round(avg, 2),
        "gainers_pct": round((gainers / total) * 100, 1) if total else 0.0,
        "losers_pct": round((losers / total) * 100, 1) if total else 0.0,
        "breadth": round((gainers - losers) / total, 3) if total else 0.0,
        "dispersion_pct": round(spread, 2),
    }
    _BREADTH_CACHE["b"] = (asyncio.get_event_loop().time(), result)
    return result


def _blend_regime(regime: dict, breadth: dict) -> dict:
    """Merge real Regime API signals with multi-coin breadth signals."""
    if not breadth.get("available"):
        return regime

    breadth_signal = {
        "name": "Market Breadth",
        "value": breadth["breadth"],
        "interpretation": "bullish" if breadth["breadth"] > 0.2 else "bearish" if breadth["breadth"] < -0.2 else "neutral",
        "weight": 0.2,
        "description": (
            f"{breadth['gainers_pct']}% gainers vs {breadth['losers_pct']}% losers "
            f"across {breadth['coin_count']} coins (avg {breadth['avg_change_24h_pct']:+.2f}%)"
        ),
    }

    signals = regime.get("signals")
    if isinstance(signals, list):
        signals = signals + [breadth_signal]
    else:
        signals = [breadth_signal]

    blended = dict(regime)
    blended["signals"] = signals
    blended["breadth"] = breadth

    # Adjust the headline stance toward the multi-coin breadth when it is clear-cut.
    if breadth["breadth"] >= 0.4 and blended.get("action") == "neutral":
        blended["action"] = "long_bias"
    elif breadth["breadth"] <= -0.4 and blended.get("action") == "neutral":
        blended["action"] = "short_bias"
    return blended


@router.get("/regime")
async def get_regime():
    server = RegimeMCPServer(api_key=settings.regime_api_key)
    try:
        regime, breadth = await asyncio.gather(
            server.fetch_regime(), _compute_market_breadth(), return_exceptions=True,
        )
        if isinstance(regime, Exception):
            logger.error(f"Regime fetch failed: {regime}")
            raise HTTPException(status_code=502, detail="Regime data unavailable")
        if isinstance(breadth, Exception):
            logger.warning(f"Market breadth failed: {breadth}")
            breadth = {"available": False}
        return _blend_regime(regime, breadth)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Regime fetch failed: {e}")
        raise HTTPException(status_code=502, detail="Regime data unavailable")


@router.get("/regime/crowd-positioning")
async def get_crowd_positioning():
    server = RegimeMCPServer(api_key=settings.regime_api_key)
    try:
        return await server.fetch_crowd_positioning()
    except Exception as e:
        logger.error(f"Crowd positioning fetch failed: {e}")
        raise HTTPException(status_code=502, detail="Crowd positioning data unavailable")


@router.get("/regime/intelligence-brief")
async def get_intelligence_brief():
    server = RegimeMCPServer(api_key=settings.regime_api_key)
    try:
        return await server.fetch_intelligence_brief()
    except Exception as e:
        logger.error(f"Intelligence brief fetch failed: {e}")
        raise HTTPException(status_code=502, detail="Intelligence brief unavailable")
