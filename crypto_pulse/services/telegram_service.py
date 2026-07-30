"""Telegram Option A Service for 1-Click Master Bot linking & trade notifications."""

import random
import string
import logging
from typing import Dict, Any, Optional
import httpx

from crypto_pulse.db.database import get_db_connection
from crypto_pulse.config.settings import settings

logger = logging.getLogger(__name__)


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
