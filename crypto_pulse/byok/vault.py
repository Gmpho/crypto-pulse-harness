"""Bring Your Own Keys (BYOK) AES-256-GCM Encrypted Credential Vault.

Enables external traders to bring their own exchange API keys (Binance, Coinbase, Kraken, OKX, Bybit, DEX private keys)
with isolated AES-256-GCM encryption per user, preventing secret exposure to LLM prompts or persistent storage.

The vault persists ciphertext to a JSON file (``vault_store_path``) using atomic
writes with ``0600`` permissions. The AES master key is **required**: a random
key generated per process would make every stored credential undecryptable
after a restart, so a missing ``VAULT_MASTER_KEY`` is a configuration error
rather than a silent fallback.
"""

import base64
import json
import logging
import os
import tempfile
import threading
from typing import Any, Dict, Optional

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

logger = logging.getLogger(__name__)


class BYOKVault:
    """Multi-tenant AES-256-GCM encrypted vault for trader credentials."""

    def __init__(self, master_key_b64: Optional[str] = None,
                 store_path: Optional[str] = None):
        if not master_key_b64 or not master_key_b64.strip():
            raise ValueError(
                "VAULT_MASTER_KEY is required for the BYOK vault; refusing to "
                "generate an ephemeral key that cannot decrypt persisted data"
            )
        try:
            key_bytes = base64.b64decode(master_key_b64)
        except Exception as exc:
            raise ValueError("VAULT_MASTER_KEY must be valid base64") from exc
        if len(key_bytes) != 32:
            raise ValueError("VAULT_MASTER_KEY must decode to exactly 32 bytes (AES-256)")

        self._aesgcm = AESGCM(key_bytes)
        self._store_path = store_path
        self._lock = threading.Lock()
        self._vault_store: Dict[str, bytes] = self._load()

    # ── persistence ────────────────────────────────────────────────────────
    def _load(self) -> Dict[str, bytes]:
        if not self._store_path or not os.path.exists(self._store_path):
            return {}
        try:
            with open(self._store_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return {
                str(user_id): base64.b64decode(payload)
                for user_id, payload in data.items()
            }
        except Exception as e:
            logger.error("[BYOK Vault] Could not load store %s: %s", self._store_path, e)
            return {}

    def _persist(self) -> None:
        """Atomically write ciphertext to disk with owner-only permissions."""
        if not self._store_path:
            return
        directory = os.path.dirname(os.path.abspath(self._store_path))
        os.makedirs(directory, exist_ok=True)
        payload = {
            user_id: base64.b64encode(blob).decode("ascii")
            for user_id, blob in self._vault_store.items()
        }
        fd, tmp_path = tempfile.mkstemp(prefix=".vault-", dir=directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(payload, f, sort_keys=True)
                f.flush()
                os.fsync(f.fileno())
            os.chmod(tmp_path, 0o600)
            os.replace(tmp_path, self._store_path)
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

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
            with self._lock:
                self._vault_store[user_id] = nonce + ciphertext
                self._persist()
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
        with self._lock:
            if user_id not in self._vault_store:
                return False
            del self._vault_store[user_id]
            self._persist()
        logger.info(f"[BYOK Vault] Removed credentials for user: {user_id}")
        return True

    def has_user(self, user_id: str) -> bool:
        """Checks if trader has registered BYOK keys."""
        return user_id in self._vault_store
