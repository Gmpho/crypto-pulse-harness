"""FastAPI Router for Option A Telegram Integration."""

import logging
import time
from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel
import httpx
from crypto_pulse.config.settings import settings
from crypto_pulse.services.telegram_service import TelegramService
from crypto_pulse.api.middleware.rls_auth import require_user, optional_user

logger = logging.getLogger(__name__)
router = APIRouter(tags=["telegram"])

BOT_API_BASE = "https://api.telegram.org"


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
async def get_telegram_status(auth: dict = Depends(require_user)):
    """Return the current user's Telegram account linking status.

    Identity comes from the signed X-User-Token header — never from a client
    query param. This is Row-Level Security: user A can only ever read their
    own status, even if they tamper with query params.
    """
    user_id = auth["user_id"]
    return TelegramService.get_status(user_id=user_id)


@router.get("/telegram/alerts")
async def list_telegram_alerts(auth: dict = Depends(optional_user)):
    """List registered price-threshold alerts (scoped to the caller's user)."""
    user_id = (auth or {}).get("user_id") or "default"
    scoped = [a for a in PRICE_ALERTS if a.get("user_id") == user_id]
    return {"alerts": scoped, "count": len(scoped)}


@router.post("/telegram/generate-link")
async def generate_telegram_link(auth: dict = Depends(require_user)):
    """Generate a new 6-digit OTP passcode for the authenticated user."""
    user_id = auth["user_id"]
    otp_code = TelegramService.generate_otp(user_id=user_id)
    bot_username = TelegramService.get_status(user_id=user_id).get("bot_username", "CryptoPulseBot")
    return {
        "status": "SUCCESS",
        "otp_code": otp_code,
        "bot_username": bot_username,
        "telegram_url": f"https://t.me/{bot_username}?start={otp_code}",
        "instructions": f"Open Telegram, search for @{bot_username}, and send: /start {otp_code}"
    }


@router.post("/telegram/test")
async def test_telegram_connection(auth: dict = Depends(require_user)):
    """Test the Telegram bot connection: verify the token, then send a test
    message to the linked chat (if one is linked)."""
    user_id = auth["user_id"]
    token = getattr(settings, "telegram_bot_token", "") or ""
    if not token or token == "your_telegram_bot_token_here":
        raise HTTPException(status_code=400, detail="No Telegram bot token configured. Add TELEGRAM_BOT_TOKEN to .env and restart the API.")

    results: dict = {"bot_valid": False, "linked": False, "test_message_sent": False}

    # 1. Verify the bot token against Telegram's API.
    async with httpx.AsyncClient(timeout=10) as client:
        me_res = await client.get(f"{BOT_API_BASE}/bot{token}/getMe")
        if me_res.status_code != 200 or not me_res.json().get("ok"):
            raise HTTPException(status_code=400, detail="Invalid Telegram bot token — getMe rejected it. Regenerate via @BotFather.")
        me = me_res.json()["result"]
        results["bot_valid"] = True
        results["bot_username"] = me.get("username")
        results["bot_name"] = me.get("first_name")

    # 2. If a chat is linked, send a test message to confirm delivery.
    status = TelegramService.get_status(user_id=user_id)
    results["linked"] = bool(status.get("linked") and status.get("chat_id"))
    if results["linked"]:
        sent = await TelegramService.send_notification(
            chat_id=status["chat_id"],
            message="🔔 *Crypto Pulse — Test Connection*\nYour bot is connected and alerts are working.",
        )
        results["test_message_sent"] = bool(sent)
        if not sent:
            results["message"] = "Bot token is valid, but the test message failed to deliver to the linked chat."
        else:
            results["message"] = "Connected! Check your Telegram — a test message was just sent."
    else:
        results["message"] = "Bot token is valid. No Telegram account linked yet — open the bot and send /start <code>."

    return {"status": "SUCCESS", **results}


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
async def create_price_alert(body: TelegramAlertInput, auth: dict = Depends(optional_user)):
    """One-click price-threshold alert: bell icon on a watchlist card registers a trigger."""
    user_id = (auth or {}).get("user_id") or "default"
    alert = {
        "id": f"alert-{int(time.time() * 1000)}",
        "user_id": user_id,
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
    status = TelegramService.get_status(user_id=user_id)
    if status.get("linked") and status.get("chat_id"):
        await TelegramService.send_notification(chat_id=status["chat_id"], message=message)

    return {"status": "SUCCESS", "message": "Price alert registered.", "alert": alert}
