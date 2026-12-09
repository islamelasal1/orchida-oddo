"""Security primitives: encryption at rest, API keys, HMAC webhooks, signing.

Implements the spec's "cyber security & archiving" section:
* End-to-end encryption of sensitive payloads at rest (Fernet / AES-128-CBC
  + HMAC) and TLS in transit (deployment concern, see docs).
* Per-company ECDSA P-256 signing keys; documents are digitally signed before
  leaving the connector.
* API keys stored hashed, with rotation support.
* HMAC-SHA256 signed webhooks with timestamp replay protection.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass
from typing import Any

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator

_fernet: Fernet | None = None


def init_crypto(key: str | bytes) -> None:
    global _fernet
    _fernet = Fernet(key if isinstance(key, bytes) else key.encode())


def get_fernet() -> Fernet:
    if _fernet is None:
        raise RuntimeError("Crypto not initialised — call init_crypto() first")
    return _fernet


def encrypt_text(plaintext: str) -> str:
    return get_fernet().encrypt(plaintext.encode()).decode()


def decrypt_text(ciphertext: str) -> str:
    return get_fernet().decrypt(ciphertext.encode()).decode()


class EncryptedJSON(TypeDecorator):
    """Transparently encrypts JSON documents at rest."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value: Any, dialect) -> str | None:
        if value is None:
            return None
        return encrypt_text(json.dumps(value, ensure_ascii=False, sort_keys=True))

    def process_result_value(self, value: str | None, dialect) -> Any:
        if value is None:
            return None
        return json.loads(decrypt_text(value))


# --- API keys -------------------------------------------------------------

ROLE_LEVELS = {"viewer": 0, "accountant": 1, "integration": 1, "admin": 2}


def generate_api_key() -> str:
    return "orch_" + secrets.token_urlsafe(27)


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


@dataclass
class Principal:
    key_id: int
    role: str
    company_id: int | None  # None => global admin
    label: str

    def can(self, min_role: str) -> bool:
        return ROLE_LEVELS.get(self.role, -1) >= ROLE_LEVELS[min_role]


# --- Webhook HMAC ---------------------------------------------------------


def webhook_signature(secret: str, timestamp: str, body: bytes) -> str:
    msg = timestamp.encode() + b"." + body
    return hmac.new(secret.encode(), msg, hashlib.sha256).hexdigest()


def verify_webhook_signature(secret: str, timestamp: str, body: bytes, signature: str, max_skew: int = 300) -> bool:
    if not isinstance(secret, str) or not secret or not isinstance(timestamp, str) or not isinstance(signature, str):
        return False
    # Fixed-format ASCII hex also avoids compare_digest raising on non-ASCII.
    if len(signature) != 64 or not all(c in "0123456789abcdef" for c in signature):
        return False
    if not timestamp.isascii() or not timestamp.isdecimal() or len(timestamp) > 16:
        return False
    try:
        ts = int(timestamp)
    except ValueError:
        return False
    if abs(time.time() - ts) > max_skew:
        return False
    expected = webhook_signature(secret, timestamp, body)
    return hmac.compare_digest(expected, signature)


# --- Document signing -----------------------------------------------------


def generate_signing_keypair() -> tuple[str, str]:
    """Returns (private_pem_encrypted, public_pem)."""
    priv = ec.generate_private_key(ec.SECP256R1())
    pem = priv.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    pub = priv.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode()
    return encrypt_text(pem), pub


def sign_payload(private_pem_encrypted: str, payload: bytes) -> str:
    priv = serialization.load_pem_private_key(decrypt_text(private_pem_encrypted).encode(), password=None)
    sig = priv.sign(payload, ec.ECDSA(hashes.SHA256()))
    return base64.b64encode(sig).decode()


def verify_signature(public_pem: str, payload: bytes, signature_b64: str) -> bool:
    from cryptography.exceptions import InvalidSignature

    pub = serialization.load_pem_public_key(public_pem.encode())
    try:
        pub.verify(base64.b64decode(signature_b64), payload, ec.ECDSA(hashes.SHA256()))
        return True
    except InvalidSignature:
        return False


def key_fingerprint(public_pem: str) -> str:
    pub = serialization.load_pem_public_key(public_pem.encode())
    der = pub.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    return hashlib.sha256(der).hexdigest()[:32]


def canonical_bytes(document: dict) -> bytes:
    """Deterministic serialisation used for signing (ETA-style canonical JSON)."""
    return json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
