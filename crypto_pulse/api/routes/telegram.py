"""FastAPI Router for Option A Telegram Integration."""

import logging
import time
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from crypto_pulse.services.telegram_service import TelegramService

logger = logging.getLogger(__name__)
router = APIRouter(tags=["telegram"])


class TelegramBindInput(BaseModel):
    otp_code: str
    chat_id: str
    telegram_username: str | None = None


class TelegramNotifyInput(BaseModel):
    chat_id: str
    message: str


class TelegramAlertInput(BaseModel):
    coin_id: str
    symbol: str
    current_price: float
    threshold_price: float
    direction: str = "above"


# In-memory price alert registry (survives per-process; DB persistence TBD)
PRICE_ALERTS: list[dict] = []


@router.get("/telegram/status")
async def get_telegram_status(user_id: int = Query(default=1)):
    """Return the current Telegram account linking status."""
    return TelegramService.get_status(user_id=user_id)


@router.get("/telegram/alerts")
async def list_telegram_alerts():
    """List registered price-threshold alerts."""
    return {"alerts": PRICE_ALERTS, "count": len(PRICE_ALERTS)}


@router.post("/telegram/generate-link")
async def generate_telegram_link(user_id: int = Query(default=1)):
    """Generate a new 6-digit OTP passcode for linking Telegram."""
    otp_code = TelegramService.generate_otp(user_id=user_id)
    bot_username = TelegramService.get_status(user_id=user_id).get("bot_username", "CryptoPulseBot")
    return {
        "status": "SUCCESS",
        "otp_code": otp_code,
        "bot_username": bot_username,
        "telegram_url": f"https://t.me/{bot_username}?start={otp_code}",
        "instructions": f"Open Telegram, search for @{bot_username}, and send: /start {otp_code}"
    }


@router.post("/telegram/bind")
async def bind_telegram_account(body: TelegramBindInput):
    """Webhook/Internal endpoint linking a Telegram chat_id to a user account via OTP."""
    success = TelegramService.verify_and_bind(
        otp_code=body.otp_code.strip(),
        chat_id=body.chat_id.strip(),
        telegram_username=body.telegram_username
    )
    if not success:
        raise HTTPException(status_code=400, detail="Invalid or expired OTP code")
    return {"status": "SUCCESS", "message": "Telegram account linked successfully!"}


@router.post("/telegram/notify")
async def send_telegram_alert(body: TelegramNotifyInput):
    """Dispatch a trade execution alert to a linked Telegram chat_id."""
    success = await TelegramService.send_notification(chat_id=body.chat_id, message=body.message)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to deliver Telegram notification")
    return {"status": "SUCCESS", "message": "Notification dispatched."}


@router.post("/telegram/alert")
async def create_price_alert(body: TelegramAlertInput):
    """One-click price-threshold alert: bell icon on a watchlist card registers a trigger."""
    alert = {
        "id": f"alert-{int(time.time() * 1000)}",
        "coin_id": body.coin_id,
        "symbol": body.symbol.upper(),
        "current_price": body.current_price,
        "threshold_price": body.threshold_price,
        "direction": body.direction,
        "created_at": time.time(),
    }
    PRICE_ALERTS.append(alert)

    message = (
        f"[ALERT SET] {alert['symbol']} {alert['direction']} "
        f"${alert['threshold_price']:,.2f} (currently ${alert['current_price']:,.2f})"
    )
    status = TelegramService.get_status()
    if status.get("linked") and status.get("chat_id"):
        await TelegramService.send_notification(chat_id=status["chat_id"], message=message)

    return {"status": "SUCCESS", "message": "Price alert registered.", "alert": alert}
