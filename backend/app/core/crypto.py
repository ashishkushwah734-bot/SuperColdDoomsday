import base64
import hashlib
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from backend.app.core.config import Settings, get_settings


class AES256GCMCipher:
    def __init__(self, key_bytes: bytes) -> None:
        if len(key_bytes) != 32:
            raise ValueError("AES-256-GCM requires a 32-byte key")
        self._aead = AESGCM(key_bytes)

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> "AES256GCMCipher":
        cfg = settings or get_settings()
        raw_b64 = cfg.aes_master_key_b64.get_secret_value().strip()
        if raw_b64:
            key = base64.b64decode(raw_b64)
            return cls(key)
        if cfg.app_env == "production":
            raise ValueError("AES_MASTER_KEY_B64 must be set in production")
        return cls(os.urandom(32))

    def encrypt(self, plaintext: bytes, aad: bytes = b"") -> bytes:
        nonce = os.urandom(12)
        ciphertext = self._aead.encrypt(nonce, plaintext, aad)
        return nonce + ciphertext

    def decrypt(self, token: bytes, aad: bytes = b"") -> bytes:
        if len(token) < 28:
            raise ValueError("Encrypted payload is truncated")
        nonce, ciphertext = token[:12], token[12:]
        return self._aead.decrypt(nonce, ciphertext, aad)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
