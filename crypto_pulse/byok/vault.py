"""Bring Your Own Keys (BYOK) AES-256-GCM Encrypted Credential Vault.

Enables external traders to bring their own exchange API keys (Binance, Coinbase, Kraken, OKX, Bybit, DEX private keys)
with isolated AES-256-GCM encryption per user, preventing secret exposure to LLM prompts or persistent storage.
"""

import os
import json
import base64
import logging
from typing import Dict, Any, Optional
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

logger = logging.getLogger(__name__)


class BYOKVault:
    """Multi-tenant AES-256-GCM encrypted vault for trader credentials."""

    def __init__(self, master_key_b64: Optional[str] = None):
        if master_key_b64 and master_key_b64.strip():
            try:
                key_bytes = base64.b64decode(master_key_b64)
                if len(key_bytes) != 32:
                    logger.warning("Provided master key is not 32 bytes; generating secure random key.")
                    key_bytes = AESGCM.generate_key(bit_length=256)
            except Exception:
                logger.warning("Invalid base64 master key; generating secure random key.")
                key_bytes = AESGCM.generate_key(bit_length=256)
        else:
            key_bytes = AESGCM.generate_key(bit_length=256)

        self._aesgcm = AESGCM(key_bytes)
        self._vault_store: Dict[str, bytes] = {}

    def store_user_credentials(self, user_id: str, credentials: Dict[str, Any]) -> bool:
        """Encrypts and stores trader exchange credentials.

        Args:
            user_id: Unique trader identifier.
            credentials: Dict containing exchange keys (e.g., binance_api_key, binance_secret_key).

        Returns:
            bool: True if encrypted and stored successfully.
        """
        if not user_id:
            raise ValueError("user_id cannot be empty")
        
        try:
            nonce = os.urandom(12)
            plaintext = json.dumps(credentials).encode("utf-8")
            ciphertext = self._aesgcm.encrypt(nonce, plaintext, user_id.encode("utf-8"))
            self._vault_store[user_id] = nonce + ciphertext
            logger.info(f"[BYOK Vault] Encrypted credentials stored for user: {user_id}")
            return True
        except Exception as e:
            logger.error(f"[BYOK Vault] Error storing credentials for user {user_id}: {e}")
            return False

    def get_user_credentials(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Decrypts and retrieves trader exchange credentials.

        Args:
            user_id: Unique trader identifier.

        Returns:
            Optional[Dict[str, Any]]: Decrypted credentials dict or None.
        """
        payload = self._vault_store.get(user_id)
        if not payload:
            return None

        try:
            nonce = payload[:12]
            ciphertext = payload[12:]
            plaintext = self._aesgcm.decrypt(nonce, ciphertext, user_id.encode("utf-8"))
            return json.loads(plaintext.decode("utf-8"))
        except Exception as e:
            logger.error(f"[BYOK Vault] Decryption failure for user {user_id}: {e}")
            return None

    def delete_user_credentials(self, user_id: str) -> bool:
        """Removes trader credentials from vault."""
        if user_id in self._vault_store:
            del self._vault_store[user_id]
            logger.info(f"[BYOK Vault] Removed credentials for user: {user_id}")
            return True
        return False

    def has_user(self, user_id: str) -> bool:
        """Checks if trader has registered BYOK keys."""
        return user_id in self._vault_store
