"""Stateless login tokens (HMAC-signed) and the TEMPORARY fixed one-time code.

The OTP is a fixed development value (settings.otp_dev_code, default 1234); nothing is sent by email or SMS.
Swap verify_otp() for a real generator + delivery channel before real use.
"""
import base64
import hashlib
import hmac
import json
import time

from fastapi import Depends, Header, HTTPException

from app.config import Settings, get_settings


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _sign(payload: str, secret: str) -> str:
    return _b64(hmac.new(secret.encode(), payload.encode(), hashlib.sha256).digest())


def identifier_kind(identifier: str) -> str:
    return "email" if "@" in identifier else "phone"


def verify_otp(otp: str, s: Settings | None = None) -> bool:
    s = s or get_settings()
    return hmac.compare_digest(otp.encode(), s.otp_dev_code.encode())


def create_token(identifier: str, s: Settings | None = None) -> tuple[str, int]:
    s = s or get_settings()
    exp = int(time.time()) + s.auth_token_ttl_hours * 3600
    payload = _b64(json.dumps({"sub": identifier, "exp": exp}, separators=(",", ":")).encode())
    return f"{payload}.{_sign(payload, s.auth_secret)}", exp


def read_token(token: str, s: Settings | None = None) -> str | None:
    """Return the email or phone (subject) for a valid, unexpired token, else None."""
    s = s or get_settings()
    try:
        payload, sig = token.split(".")
        if not hmac.compare_digest(sig, _sign(payload, s.auth_secret)):
            return None
        data = json.loads(_unb64(payload))
        return data["sub"] if data["exp"] > time.time() else None
    except (ValueError, KeyError, TypeError):
        return None


def require_user(authorization: str | None = Header(default=None)) -> str:
    scheme, _, token = (authorization or "").partition(" ")
    subject = read_token(token) if scheme.lower() == "bearer" and token else None
    if subject is None:
        raise HTTPException(401, "Not signed in or session expired", headers={"WWW-Authenticate": "Bearer"})
    return subject


CurrentUser = Depends(require_user)
