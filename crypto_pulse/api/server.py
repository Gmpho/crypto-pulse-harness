"""FastAPI REST Layer for Crypto Pulse 2026 — cleanly separates frontend from core logic."""

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from crypto_pulse.api.routes import regime, market, backtest, execution, bot, memory, chat

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Crypto Pulse API server starting…")
    yield
    logger.info("Crypto Pulse API server shutting down.")


app = FastAPI(
    title="Crypto Pulse 2026 API",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(regime.router, prefix="/api/v1")
app.include_router(market.router, prefix="/api/v1")
app.include_router(backtest.router, prefix="/api/v1")
app.include_router(execution.router, prefix="/api/v1")
app.include_router(bot.router, prefix="/api/v1")
app.include_router(memory.router, prefix="/api/v1")
app.include_router(chat.router)



@app.get("/health")
async def health():
    return {"status": "ok", "service": "crypto-pulse-api", "version": "0.2.0"}
