"""Unit tests for BYOK AES-256-GCM Encrypted Vault."""

import pytest
from crypto_pulse.byok.vault import BYOKVault


def test_byok_vault_encryption_decryption():
    vault = BYOKVault()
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
    vault = BYOKVault()
    user1 = "trader_1"
    user2 = "trader_2"

    vault.store_user_credentials(user1, {"api_key": "key_1"})
    vault.store_user_credentials(user2, {"api_key": "key_2"})

    assert vault.get_user_credentials(user1)["api_key"] == "key_1"
    assert vault.get_user_credentials(user2)["api_key"] == "key_2"


def test_byok_vault_delete():
    vault = BYOKVault()
    user_id = "trader_bob"
    vault.store_user_credentials(user_id, {"key": "secret"})

    assert vault.delete_user_credentials(user_id) is True
    assert vault.get_user_credentials(user_id) is None
