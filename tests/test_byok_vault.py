"""Unit tests for BYOK AES-256-GCM Encrypted Vault."""

import base64
import os

import pytest

from crypto_pulse.byok.vault import BYOKVault

TEST_KEY = base64.b64encode(b"k" * 32).decode()


def test_byok_vault_requires_master_key():
    with pytest.raises(ValueError):
        BYOKVault()


def test_byok_vault_encryption_decryption():
    vault = BYOKVault(TEST_KEY)
    user_id = "trader_alice_99"
    creds = {
        "binance_api_key": "alice_key_12345",
        "binance_secret_key": "alice_secret_67890",
    }

    assert vault.store_user_credentials(user_id, creds) is True
    assert vault.has_user(user_id) is True

    decrypted = vault.get_user_credentials(user_id)
    assert decrypted is not None
    assert decrypted["binance_api_key"] == "alice_key_12345"
    assert decrypted["binance_secret_key"] == "alice_secret_67890"


def test_byok_vault_user_isolation():
    vault = BYOKVault(TEST_KEY)
    user1 = "trader_1"
    user2 = "trader_2"

    vault.store_user_credentials(user1, {"api_key": "key_1"})
    vault.store_user_credentials(user2, {"api_key": "key_2"})

    assert vault.get_user_credentials(user1)["api_key"] == "key_1"
    assert vault.get_user_credentials(user2)["api_key"] == "key_2"


def test_byok_vault_delete():
    vault = BYOKVault(TEST_KEY)
    user_id = "trader_bob"
    vault.store_user_credentials(user_id, {"key": "secret"})

    assert vault.delete_user_credentials(user_id) is True
    assert vault.get_user_credentials(user_id) is None


def test_byok_vault_persists_encrypted_atomically(tmp_path):
    path = tmp_path / "vault.json"
    vault = BYOKVault(TEST_KEY, store_path=str(path))
    vault.store_user_credentials("carol", {"api_key": "persisted"})

    # File exists with owner-only permissions and contains no plaintext secret.
    assert path.exists()
    assert oct(os.stat(path).st_mode & 0o777) == "0o600"
    raw = path.read_text()
    assert "persisted" not in raw

    # A fresh instance with the same master key can read it back.
    reloaded = BYOKVault(TEST_KEY, store_path=str(path))
    assert reloaded.get_user_credentials("carol")["api_key"] == "persisted"
