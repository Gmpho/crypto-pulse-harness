"""Telegram Option A Service for 1-Click Master Bot linking & trade notifications."""

import asyncio
import random
import string
import logging
from typing import Dict, Any, Optional
import httpx

from crypto_pulse.db.database import get_db_connection
from crypto_pulse.config.settings import settings

logger = logging.getLogger(__name__)

BOT_API_BASE = "https://api.telegram.org"


class TelegramPoller:
    """Long-polls Telegram for /start <otp> messages and binds the chat to a user.

    Mirrors the WhaleFeed lifecycle (start/stop/_run) so the FastAPI lifespan can
    manage it. No token configured -> poller is a no-op.
    """

    def __init__(self, poll_timeout: int = 30):
        self.poll_timeout = poll_timeout
        self._offset: int | None = None
        self._task: Optional[asyncio.Task] = None
        self._closed = False

    @property
    def enabled(self) -> bool:
        token = getattr(settings, "telegram_bot_token", "") or ""
        return token != "" and token != "your_telegram_bot_token_here"

    def start(self):
        if not self.enabled:
            logger.info("TelegramPoller disabled (no telegram_bot_token configured)")
            return
        if self._task is None or self._task.done():
            self._closed = False
            self._task = asyncio.create_task(self._run(), name="telegram-poller")
            logger.info("TelegramPoller started (getUpdates long-poll)")

    def stop(self):
        self._closed = True
        if self._task:
            self._task.cancel()
            self._task = None
        logger.info("TelegramPoller stopped")

    async def _run(self):
        while not self._closed:
            try:
                await self._poll_once()
            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.warning(f"TelegramPoller error: {e}")
            await asyncio.sleep(1.0)

    async def _poll_once(self):
        token = getattr(settings, "telegram_bot_token", "") or ""
        if not token or token == "your_telegram_bot_token_here":
            return
        params = {"timeout": self.poll_timeout, "allowed_updates": ["message"]}
        if self._offset is not None:
            params["offset"] = self._offset
        async with httpx.AsyncClient(timeout=self.poll_timeout + 10) as client:
            res = await client.get(f"{BOT_API_BASE}/bot{token}/getUpdates", params=params)
            if res.status_code != 200:
                logger.warning(f"getUpdates failed ({res.status_code}): {res.text[:200]}")
                return
            updates = res.json().get("result", [])
        for update in updates:
            self._offset = int(update["update_id"]) + 1
            await self._handle_update(update)

    async def _handle_update(self, update: Dict):
        message = update.get("message") or {}
        text = (message.get("text") or "").strip()
        chat = message.get("chat") or {}
        chat_id = chat.get("id")
        username = (chat.get("username") or chat.get("first_name") or None)
        if not chat_id or not text.lower().startswith("/start"):
            return
        parts = text.split()
        otp = parts[1] if len(parts) > 1 else None
        if not otp:
            await self._reply(chat_id, "Send /start <code> with the 6-digit code shown in the dashboard.")
            return
        ok = TelegramService.verify_and_bind(otp.strip(), str(chat_id), telegram_username=username)
        if ok:
            await self._reply(
                chat_id,
                "✅ *Linked!* Your Telegram account is now connected to Crypto Pulse.\n"
                "You'll receive trade fill alerts and profit reports here.",
            )
            logger.info(f"Telegram chat {chat_id} bound to user via OTP {otp}")
        else:
            await self._reply(chat_id, "❌ Invalid or expired code. Open the dashboard and tap \"Generate Link\" for a fresh code.")

    async def _reply(self, chat_id, text: str):
        token = getattr(settings, "telegram_bot_token", "") or ""
        if not token:
            return
        async with httpx.AsyncClient(timeout=5.0) as client:
            try:
                await client.post(
                    f"{BOT_API_BASE}/bot{token}/sendMessage",
                    json={"chat_id": chat_id, "text": text, "parse_mode": "Markdown"},
                )
            except Exception as e:
                logger.warning(f"Telegram reply failed: {e}")


class TelegramService:
    """Handles OTP generation, database linking, and notification dispatches."""

    @staticmethod
    def generate_otp(user_id: int = 1) -> str:
        """Generate a unique 6-digit OTP code for Telegram linking (e.g. CP-89412)."""
        random_code = "".join(random.choices(string.digits, k=5))
        otp_code = f"CP-{random_code}"

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET otp_code = ? WHERE id = ?;", (otp_code, user_id))
        conn.commit()
        conn.close()
        logger.info(f"Generated Telegram OTP {otp_code} for user {user_id}")
        return otp_code

    @staticmethod
    def verify_and_bind(otp_code: str, chat_id: str, telegram_username: Optional[str] = None) -> bool:
        """Bind a Telegram chat_id to a user account using their unique OTP code."""
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE otp_code = ?;", (otp_code,))
        row = cursor.fetchone()

        if not row:
            conn.close()
            logger.warning(f"Failed Telegram link attempt with invalid OTP: {otp_code}")
            return False

        user_id = row["id"]
        cursor.execute(
            "UPDATE users SET telegram_chat_id = ?, telegram_username = ?, otp_code = NULL WHERE id = ?;",
            (str(chat_id), telegram_username, user_id)
        )
        conn.commit()
        conn.close()
        logger.info(f"Successfully bound Telegram chat_id {chat_id} to user_id {user_id}")
        return True

    @staticmethod
    def get_status(user_id: int = 1) -> Dict[str, Any]:
        """Return Telegram link status for a user."""
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT telegram_chat_id, telegram_username, otp_code FROM users WHERE id = ?;", (user_id,))
        row = cursor.fetchone()
        conn.close()

        if not row:
            return {"linked": False, "otp_code": None, "telegram_username": None}

        linked = bool(row["telegram_chat_id"])
        return {
            "linked": linked,
            "chat_id": row["telegram_chat_id"],
            "telegram_username": row["telegram_username"],
            "otp_code": row["otp_code"] or TelegramService.generate_otp(user_id),
            "bot_username": getattr(settings, "telegram_bot_username", "CryptoPulseBot"),
        }

    @staticmethod
    async def send_notification(chat_id: str, message: str) -> bool:
        """Send a Markdown-formatted trade alert to a linked Telegram chat_id."""
        bot_token = getattr(settings, "telegram_bot_token", None)
        if not bot_token:
            logger.info(f"[SIMULATED TELEGRAM ALERT to {chat_id}]: {message}")
            return True

        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        payload = {"chat_id": chat_id, "text": message, "parse_mode": "Markdown"}

        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.post(url, json=payload)
                return res.status_code == 200
        except Exception as e:
            logger.error(f"Failed to send Telegram notification to {chat_id}: {e}")
            return False
