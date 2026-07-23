"""Regime API Webhook Handler.

Receives regime transition alerts and triggers strategy adjustments.
"""

import asyncio
import logging
from typing import Optional, Dict, Any
from fastapi import FastAPI, Request, HTTPException

logger = logging.getLogger(__name__)

app = FastAPI(title="Crypto Pulse 2026 - Regime Webhook")

_current_regime: Dict[str, Any] = {"regime": "unknown", "confidence": 0}
_regime_callbacks: list = []


def on_regime_change(callback):
    """Register a callback fired when regime transitions occur."""
    _regime_callbacks.append(callback)
    return callback


@app.get("/health")
async def health():
    return {"status": "ok", "service": "crypto-pulse-regime-webhook"}


@app.get("/regime/current")
async def get_current_regime():
    return _current_regime


@app.post("/webhook/regime")
async def handle_regime_webhook(request: Request):
    """Receives regime transition webhook from getregime.com."""
    try:
        payload = await request.json()
        regime = payload.get("regime", "unknown")
        confidence = payload.get("confidence", 0)
        previous = payload.get("previous_regime", "unknown")

        _current_regime.update(
            {
                "regime": regime,
                "confidence": confidence,
                "previous_regime": previous,
                "timestamp": payload.get("timestamp", ""),
            }
        )

        logger.info(f"Regime transition: {previous} -> {regime} ({confidence}% confidence)")

        for cb in _regime_callbacks:
            try:
                if asyncio.iscoroutinefunction(cb):
                    await cb(_current_regime)
                else:
                    cb(_current_regime)
            except Exception as e:
                logger.error(f"Regime webhook callback error: {e}")

        return {"status": "ok", "regime": regime}

    except Exception as e:
        logger.error(f"Regime webhook processing error: {e}")
        raise HTTPException(status_code=400, detail=str(e))


async def run_webhook_server(host: str = "0.0.0.0", port: int = 8010):
    """Runs the regime webhook FastAPI server."""
    import uvicorn
    config = uvicorn.Config(app, host=host, port=port, log_level="info")
    server = uvicorn.Server(config)
    await server.serve()
