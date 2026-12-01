"""Hummingbot-compatible secret encryption.

Replicates Hummingbot's ETHKeyFileSecretManager (Web3 v3 keyfile format) so the
API can write connector config files that Hummingbot can decrypt on startup.
Fixes the recurring `binascii.Error: Non-hexadecimal digit found` crash caused
by plaintext keys being written into `connectors/<exchange>_api_keys.yml`.
"""

import binascii
import json
import os
import logging

from eth_account import Account
from eth_keyfile.keyfile import (
    DKLEN,
    SCRYPT_P,
    SCRYPT_R,
    Random,
    _pbkdf2_hash,
    _scrypt_hash,
    big_endian_to_int,
    encode_hex_no_prefix,
    encrypt_aes_ctr,
    get_default_work_factor_for_kdf,
    keccak,
)

logger = logging.getLogger(__name__)

DEFAULT_KDF = "pbkdf2"


def get_password() -> str:
    """Return the Hummingbot config password.

    No default is allowed: a hardcoded password would let anyone with a copy of
    this source decrypt every tenant's connector file. ``HUMMINGBOT_PASSWORD``
    must be set (and must match the value Hummingbot itself uses).
    """
    password = os.environ.get("HUMMINGBOT_PASSWORD", "")
    if not password:
        # pydantic-settings reads .env into the Settings object, not os.environ.
        try:
            from crypto_pulse.config.settings import settings

            password = settings.hummingbot_password or ""
        except Exception:
            password = ""
    if not password:
        raise RuntimeError(
            "HUMMINGBOT_PASSWORD is not set; refusing to encrypt/decrypt connector secrets"
        )
    return password


def _create_v3_keyfile_json(message_to_encrypt: bytes, password: bytes,
                            kdf: str = DEFAULT_KDF, work_factor: int | None = None) -> dict:
    """Mirror of Hummingbot's config_crypt._create_v3_keyfile_json."""
    salt = Random.get_random_bytes(16)

    if work_factor is None:
        work_factor = get_default_work_factor_for_kdf(kdf)

    if kdf == "pbkdf2":
        derived_key = _pbkdf2_hash(
            password,
            hash_name="sha256",
            salt=salt,
            iterations=work_factor,
            dklen=DKLEN,
        )
        kdfparams = {
            "c": work_factor,
            "dklen": DKLEN,
            "prf": "hmac-sha256",
            "salt": encode_hex_no_prefix(salt),
        }
    elif kdf == "scrypt":
        derived_key = _scrypt_hash(
            password,
            salt=salt,
            buflen=DKLEN,
            r=SCRYPT_R,
            p=SCRYPT_P,
            n=work_factor,
        )
        kdfparams = {
            "dklen": DKLEN,
            "n": work_factor,
            "r": SCRYPT_R,
            "p": SCRYPT_P,
            "salt": encode_hex_no_prefix(salt),
        }
    else:
        raise NotImplementedError(f"KDF not implemented: {kdf}")

    iv = big_endian_to_int(Random.get_random_bytes(16))
    encrypt_key = derived_key[:16]
    ciphertext = encrypt_aes_ctr(message_to_encrypt, encrypt_key, iv)
    mac = keccak(derived_key[16:32] + ciphertext)

    return {
        "crypto": {
            "cipher": "aes-128-ctr",
            "cipherparams": {
                "iv": encode_hex_no_prefix(iv.to_bytes((iv.bit_length() + 7) // 8 or 1, "big")),
            },
            "ciphertext": encode_hex_no_prefix(ciphertext),
            "kdf": kdf,
            "kdfparams": kdfparams,
            "mac": encode_hex_no_prefix(mac),
        },
        "version": 3,
        "alias": "",
    }


def encrypt_secret_value(value: str, password: str | None = None) -> str:
    """Encrypt a plaintext secret into Hummingbot's hex-encoded v3 keyfile format."""
    password = password or get_password()
    password_bytes = password.encode()
    value_bytes = value.encode()
    keyfile_json = _create_v3_keyfile_json(value_bytes, password_bytes)
    json_str = json.dumps(keyfile_json)
    return binascii.hexlify(json_str.encode()).decode()


def decrypt_secret_value(value: str, password: str | None = None) -> str:
    """Decrypt a Hummingbot-encrypted value back to plaintext."""
    password = password or get_password()
    value = binascii.unhexlify(value)
    return Account.decrypt(value.decode(), password).decode()


def try_decrypt_secret_value(value: str) -> str:
    """Decrypt if the value looks encrypted; otherwise return it unchanged.

    Guards against legacy plaintext connector files written before encryption
    support, so status/balance endpoints never crash on stale config.
    """
    if not value:
        return value
    try:
        return decrypt_secret_value(value)
    except Exception as e:  # noqa: BLE001
        logger.debug(f"Value not hummingbot-encrypted, returning as-is: {e}")
        return value
