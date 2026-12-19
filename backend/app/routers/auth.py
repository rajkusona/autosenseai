import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, field_validator

from app.config import get_settings
from app.services.auth import create_token, identifier_kind, require_user, verify_otp

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _identifier(v: str) -> str:
    """Normalise an email (lower-case) or phone number (digits with optional leading +)."""
    v = v.strip()
    if "@" in v:
        v = v.lower()
        local, _, domain = v.partition("@")
        if not local or "." not in domain or len(v) > 120 or " " in v:
            raise ValueError("Enter a valid email address")
        return v
    if not re.fullmatch(r"\+?[\d\s().-]{7,20}", v):
        raise ValueError("Enter a valid email address or phone number")
    digits = re.sub(r"\D", "", v)
    if not 7 <= len(digits) <= 15:
        raise ValueError("Phone number must have 7 to 15 digits")
    return ("+" if v.startswith("+") else "") + digits


class OtpRequest(BaseModel):
    identifier: str  # email or phone number

    _v = field_validator("identifier")(_identifier)


class OtpVerify(OtpRequest):
    otp: str

    @field_validator("otp")
    @classmethod
    def _otp(cls, v: str) -> str:
        v = v.strip()
        if not v.isdigit() or not 4 <= len(v) <= 8:
            raise ValueError("The code must be 4 to 8 digits")
        return v


@router.post("/request-otp")
def request_otp(body: OtpRequest):
    """TEMPORARY: nothing is sent by email or SMS; the code is the fixed dev code and the response says so."""
    kind = identifier_kind(body.identifier)
    channel = "email" if kind == "email" else "SMS"
    return {"sent": True, "identifier": body.identifier, "kind": kind, "temporary_otp": True,
            "message": f"Temporary login mode: no {channel} is sent. Use code {get_settings().otp_dev_code}."}


@router.post("/verify-otp")
def verify(body: OtpVerify):
    if not verify_otp(body.otp):
        raise HTTPException(401, "Incorrect code")
    token, exp = create_token(body.identifier)
    return {"token": token, "identifier": body.identifier, "kind": identifier_kind(body.identifier), "expires_at": exp}


@router.get("/me")
def me(identifier: str = Depends(require_user)):
    return {"identifier": identifier, "kind": identifier_kind(identifier)}
