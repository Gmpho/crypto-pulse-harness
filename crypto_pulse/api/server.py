import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from crypto_pulse.api.routes import regime, market, backtest, execution, bot, memory, chat, whop, telegram, system, auth
from crypto_pulse.api.middleware.rate_limit import RateLimitMiddleware
from crypto_pulse.config.settings import settings
from crypto_pulse.mqtt import get_mqtt_client

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Crypto Pulse API server starting…")
    mqtt = get_mqtt_client()
    mqtt.connect()
    from crypto_pulse.api.routes.system import whale_feed
    whale_feed.start()
    from crypto_pulse.services.telegram_service import TelegramPoller
    telegram_poller = TelegramPoller()
    telegram_poller.start()
    yield
    telegram_poller.stop()
    whale_feed.stop()
    mqtt.disconnect()
    logger.info("Crypto Pulse API server shutting down.")


app = FastAPI(
    title="Crypto Pulse 2026 API",
    description="Agentic Crypto Trading Platform REST & Streaming API layer.",
    version="0.2.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

_cors_origins = [o.strip() for o in (settings.cors_origins or "").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    # A wildcard origin cannot be combined with credentials (and would let any
    # site replay a user's session). Only enable credentials for explicit origins.
    allow_credentials="*" not in _cors_origins,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-API-Key", "X-User-Token", "Authorization"],
)

# Per-client-IP rate limiting — added last so it runs first (innermost wrapper).
app.add_middleware(
    RateLimitMiddleware,
    enabled=settings.rate_limit_enabled,
    per_minute=settings.rate_limit_per_minute,
    burst=settings.rate_limit_burst,
)


@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError):
    """Handles domain validation errors cleanly."""
    logger.warning(f"Validation error on {request.url}: {exc}")
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"status": "error", "code": 400, "message": str(exc)},
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Catches unhandled errors and logs telemetry safely."""
    logger.error(f"Unhandled server exception on {request.url}: {exc}")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"status": "error", "code": 500, "message": "Internal Server Error"},
    )


app.include_router(regime.router, prefix="/api/v1")
app.include_router(market.router, prefix="/api/v1")
app.include_router(backtest.router, prefix="/api/v1")
app.include_router(execution.router, prefix="/api/v1")
app.include_router(bot.router, prefix="/api/v1")
app.include_router(memory.router, prefix="/api/v1")
app.include_router(telegram.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1")
app.include_router(system.router, prefix="/api/v1")
app.include_router(chat.router)
app.include_router(whop.router)

# Paper Lab sandbox — fully removed in production when PAPER_LAB_ENABLED=false
if settings.paper_lab_enabled:
    from crypto_pulse.api.routes import lab as lab_routes

    app.include_router(lab_routes.router, prefix="/api/v1")
    logger.info("Paper Lab sandbox enabled: /api/v1/lab/*")



@app.get("/health", tags=["system"])
async def health():
    return {"status": "ok", "service": "crypto-pulse-api", "version": "0.2.0"}

