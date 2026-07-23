"""Market regime intelligence endpoints."""

import logging
from fastapi import APIRouter, HTTPException
from crypto_pulse.mcp.regime_server import RegimeMCPServer
from crypto_pulse.config.settings import settings

logger = logging.getLogger(__name__)
router = APIRouter(tags=["regime"])


@router.get("/regime")
async def get_regime():
    server = RegimeMCPServer(api_key=settings.regime_api_key)
    try:
        return await server.fetch_regime()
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
