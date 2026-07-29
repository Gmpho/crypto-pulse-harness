"""Shared API key auth dependency for sensitive endpoints."""

import logging
from fastapi import Header, HTTPException, Depends
from crypto_pulse.config.settings import settings

logger = logging.getLogger(__name__)


async def require_api_key(x_api_key: str = Header(...)):
    if not settings.api_secret_key:
        logger.warning("API_SECRET_KEY not set — auth disabled")
        return
    if x_api_key != settings.api_secret_key:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")
