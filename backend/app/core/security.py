import base64
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
from typing import Any

import jwt
from passlib.context import CryptContext

from app.core.config import get_settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(
    subject: str,
    expires_delta: timedelta | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    settings = get_settings()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload: dict[str, Any] = {"sub": subject, "exp": expire}
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])


def generate_otp_code() -> str:
    """Generate a cryptographically random 6-digit verification/reset code."""
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp_code(email: str, purpose: str, code: str) -> str:
    """Derive a salted HMAC-SHA256 digest for single-use verification/reset codes."""
    settings = get_settings()
    msg = f"{email.lower().strip()}:{purpose}:{code.strip()}".encode("utf-8")
    return hmac.new(settings.SECRET_KEY.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def verify_otp_code(email: str, purpose: str, code: str, expected_hash: str | None) -> bool:
    if not expected_hash:
        return False
    candidate = hash_otp_code(email, purpose, code)
    return hmac.compare_digest(candidate, expected_hash)


def _derive_key_stream(secret: bytes, nonce: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        block = hmac.new(
            secret, nonce + counter.to_bytes(4, "big"), hashlib.sha256
        ).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])


def encrypt_secret(plaintext: str) -> str:
    """Encrypt an integration API key using authenticated HMAC-SHA256 CTR mode."""
    settings = get_settings()
    master = hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest()
    nonce = secrets.token_bytes(16)
    data = plaintext.encode("utf-8")
    stream = _derive_key_stream(master, nonce, len(data))
    cipher = bytes(a ^ b for a, b in zip(data, stream))
    tag = hmac.new(master, nonce + cipher, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(nonce + tag + cipher).decode("ascii")


def decrypt_secret(token: str) -> str:
    """Decrypt and verify an integration API key produced by encrypt_secret."""
    settings = get_settings()
    master = hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest()
    raw = base64.urlsafe_b64decode(token.encode("ascii"))
    if len(raw) < 48:
        raise ValueError("Invalid encrypted payload")
    nonce, tag, cipher = raw[:16], raw[16:48], raw[48:]
    expected = hmac.new(master, nonce + cipher, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected):
        raise ValueError("Integrity check failed")
    stream = _derive_key_stream(master, nonce, len(cipher))
    plain = bytes(a ^ b for a, b in zip(cipher, stream))
    return plain.decode("utf-8")


def mask_secret(value: str) -> str:
    v = (value or "").strip()
    if len(v) <= 8:
        return "*" * len(v)
    return f"{v[:4]}...{v[-4:]}"
