"""
Authentication and identity schemas.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.app.database.domain.enums import UserRole

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
_PHONE_RE = re.compile(r"^[6-9]\d{9}$")
_PIN_RE = re.compile(r"^\d{6}$")
_GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$")


def _validate_email(value: str) -> str:
    value = value.strip().lower()
    if not _EMAIL_RE.match(value):
        raise ValueError("Enter a valid email address.")
    return value


def _validate_password(value: str) -> str:
    if len(value) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if len(value) > 128:
        raise ValueError("Password must not exceed 128 characters.")
    if not any(c.isalpha() for c in value):
        raise ValueError("Password must contain at least one letter.")
    if not any(c.isdigit() for c in value):
        raise ValueError("Password must contain at least one digit.")
    return value


class LoginRequest(BaseModel):
    email: str
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return _validate_email(v)


class FarmerRegisterRequest(BaseModel):
    email: str
    password: str
    full_name: str = Field(min_length=2, max_length=160)
    phone: Optional[str] = None
    state: Optional[str] = Field(default=None, max_length=64)
    district: Optional[str] = Field(default=None, max_length=64)
    taluk: Optional[str] = Field(default=None, max_length=64)
    village: Optional[str] = Field(default=None, max_length=96)
    pin_code: Optional[str] = None
    land_area_acres: Optional[float] = Field(default=None, ge=0, le=10000)
    crop_ids: list[str] = Field(default_factory=list, max_length=30)

    @field_validator("email")
    @classmethod
    def _email_check(cls, v: str) -> str:
        return _validate_email(v)

    @field_validator("password")
    @classmethod
    def _pwd(cls, v: str) -> str:
        return _validate_password(v)

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: Optional[str]) -> Optional[str]:
        if v in (None, ""):
            return None
        digits = re.sub(r"\D", "", v)
        if len(digits) == 12 and digits.startswith("91"):
            digits = digits[2:]
        if not _PHONE_RE.match(digits):
            raise ValueError("Enter a valid 10-digit Indian mobile number.")
        return digits

    @field_validator("pin_code")
    @classmethod
    def _pin(cls, v: Optional[str]) -> Optional[str]:
        if v in (None, ""):
            return None
        if not _PIN_RE.match(str(v).strip()):
            raise ValueError("PIN code must be exactly 6 digits.")
        return str(v).strip()


class BuyerRegisterRequest(BaseModel):
    email: str
    password: str
    full_name: str = Field(min_length=2, max_length=160, description="Primary contact person")
    phone: Optional[str] = None
    organization_name: str = Field(min_length=2, max_length=200)
    organization_type: Optional[str] = Field(default=None, max_length=96)
    gstin: Optional[str] = None
    industry_name: str = Field(min_length=2, max_length=200)
    category: Literal[
        "food_processing",
        "flour_mill",
        "rice_mill",
        "oil_processing",
        "fruit_processing",
        "vegetable_processing",
        "dehydration",
        "pulp_and_puree",
        "wholesale_buyer",
        "retail_buyer",
    ]
    address_line: Optional[str] = Field(default=None, max_length=255)
    state: Optional[str] = Field(default=None, max_length=64)
    district: Optional[str] = Field(default=None, max_length=64)
    pin_code: Optional[str] = None
    annual_capacity_mt: Optional[float] = Field(default=None, ge=0)
    business_registration_number: Optional[str] = Field(default=None, max_length=128)
    business_registration_type: Optional[str] = Field(default=None, max_length=64)
    supported_commodities: list[str] = Field(default_factory=list, max_length=100)
    processing_capacity_note: Optional[str] = Field(default=None, max_length=255)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return _validate_email(v)

    @field_validator("password")
    @classmethod
    def _pwd(cls, v: str) -> str:
        return _validate_password(v)

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: Optional[str]) -> Optional[str]:
        if v in (None, ""):
            return None
        digits = re.sub(r"\D", "", v)
        if len(digits) == 12 and digits.startswith("91"):
            digits = digits[2:]
        if not _PHONE_RE.match(digits):
            raise ValueError("Enter a valid 10-digit Indian mobile number.")
        return digits

    @field_validator("pin_code")
    @classmethod
    def _pin(cls, v: Optional[str]) -> Optional[str]:
        if v in (None, ""):
            return None
        if not _PIN_RE.match(str(v).strip()):
            raise ValueError("PIN code must be exactly 6 digits.")
        return str(v).strip()

    @field_validator("gstin")
    @classmethod
    def _gstin(cls, v: Optional[str]) -> Optional[str]:
        if v in (None, ""):
            return None
        value = str(v).strip().upper()
        if not _GSTIN_RE.match(value):
            raise ValueError("Enter a valid 15-character GSTIN.")
        return value


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _pwd(cls, v: str) -> str:
        return _validate_password(v)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=10)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    phone: Optional[str] = None
    role: UserRole
    full_name: str
    is_active: bool
    is_verified: bool
    last_login_at: Optional[datetime] = None
    created_at: Optional[datetime] = None


class FarmerProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    farmer_code: str
    state: Optional[str] = None
    district: Optional[str] = None
    taluk: Optional[str] = None
    village: Optional[str] = None
    pin_code: Optional[str] = None
    land_area_acres: Optional[float] = None
    farming_type: Optional[str] = None


class BuyerProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    buyer_code: str
    organization_name: str
    organization_type: Optional[str] = None
    gstin: Optional[str] = None
    contact_person: Optional[str] = None
    contact_phone: Optional[str] = None
    contact_email: Optional[str] = None
    is_approved: bool
    verification: str
    rejection_reason: Optional[str] = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Access token lifetime in seconds")
    user: UserOut


class MeResponse(BaseModel):
    user: UserOut
    farmer_profile: Optional[FarmerProfileOut] = None
    buyer_profile: Optional[BuyerProfileOut] = None
    permissions: list[str] = Field(default_factory=list)


class FarmerProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    phone: Optional[str] = None
    state: Optional[str] = Field(default=None, max_length=64)
    district: Optional[str] = Field(default=None, max_length=64)
    taluk: Optional[str] = Field(default=None, max_length=64)
    village: Optional[str] = Field(default=None, max_length=96)
    pin_code: Optional[str] = None
    land_area_acres: Optional[float] = Field(default=None, ge=0, le=10000)
    farming_type: Optional[str] = Field(default=None, max_length=64)
    notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("pin_code")
    @classmethod
    def _pin(cls, v: Optional[str]) -> Optional[str]:
        if v in (None, ""):
            return None
        if not _PIN_RE.match(str(v).strip()):
            raise ValueError("PIN code must be exactly 6 digits.")
        return str(v).strip()

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: Optional[str]) -> Optional[str]:
        if v in (None, ""):
            return None
        digits = re.sub(r"\D", "", v)
        if len(digits) == 12 and digits.startswith("91"):
            digits = digits[2:]
        if not _PHONE_RE.match(digits):
            raise ValueError("Enter a valid 10-digit Indian mobile number.")
        return digits


class BuyerProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    phone: Optional[str] = None
    organization_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    organization_type: Optional[str] = Field(default=None, max_length=96)
    contact_person: Optional[str] = Field(default=None, max_length=160)
    website: Optional[str] = Field(default=None, max_length=255)

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: Optional[str]) -> Optional[str]:
        if v in (None, ""):
            return None
        digits = re.sub(r"\D", "", v)
        if len(digits) == 12 and digits.startswith("91"):
            digits = digits[2:]
        if not _PHONE_RE.match(digits):
            raise ValueError("Enter a valid 10-digit Indian mobile number.")
        return digits


class FarmerCropIn(BaseModel):
    crop_id: str = Field(min_length=2, max_length=64)
    season: str = Field(default="Kharif", max_length=32)
    area_acres: Optional[float] = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _season(self) -> "FarmerCropIn":
        allowed = {"Kharif", "Rabi", "Summer", "Perennial", "Annual"}
        if self.season not in allowed:
            raise ValueError(f"Season must be one of: {', '.join(sorted(allowed))}.")
        return self


class FarmerCropOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    crop_id: str
    season: str
    area_acres: Optional[float] = None
