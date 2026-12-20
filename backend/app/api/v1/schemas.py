"""Request/response models for the identity part of /v1 (docs/04)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.auth.passwords import MAX_LENGTH, MIN_LENGTH

Role = Literal["owner", "admin", "builder", "reviewer", "viewer"]
Region = Literal["in", "eu", "us"]
LlmMode = Literal["off", "local_only", "any"]
LOCALE_PATTERN = r"^[a-z]{2,3}(-[A-Z]{2})?$"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ── Auth ────────────────────────────────────────────────────────────
class RegisterIn(Strict):
    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=MIN_LENGTH, max_length=MAX_LENGTH)
    full_name: str = Field(min_length=1, max_length=120)
    locale: str = Field("en", pattern=LOCALE_PATTERN)


class TokenIn(Strict):
    token: str = Field(min_length=10, max_length=200)


class LoginIn(Strict):
    email: EmailStr
    password: str = Field(min_length=1, max_length=MAX_LENGTH)
    totp_code: str | None = Field(None, pattern=r"^([0-9]{6}|[a-z2-7]{5}-[a-z2-7]{5})$",
                                  description="6-digit TOTP code or a one-time recovery code")


class EmailIn(Strict):
    email: EmailStr


class ResetConfirmIn(Strict):
    token: str = Field(min_length=10, max_length=200)
    new_password: str = Field(min_length=MIN_LENGTH, max_length=MAX_LENGTH)


class TotpBeginOut(BaseModel):
    otpauth_uri: str
    secret: str


class CodeIn(Strict):
    code: str = Field(pattern=r"^[0-9]{6}$")


class RecoveryCodesOut(BaseModel):
    recovery_codes: list[str]


class MembershipOut(BaseModel):
    org_id: str
    org_name: str | None = None
    user_id: str
    email: str
    role: Role
    joined_at: datetime


class MeOut(BaseModel):
    id: str
    email: str
    full_name: str | None
    email_verified: bool
    mfa_enabled: bool
    locale: str
    memberships: list[MembershipOut]
    csrf_token: str | None = Field(None, description="Send as X-CSRF-Token on mutating requests (sessions only)")


# ── Orgs ────────────────────────────────────────────────────────────
class OrgCreateIn(Strict):
    name: str = Field(min_length=2, max_length=120)
    region: Region
    default_locale: str = Field("en", pattern=LOCALE_PATTERN)


class OrgPatchIn(Strict):
    name: str | None = Field(None, min_length=2, max_length=120)
    default_locale: str | None = Field(None, pattern=LOCALE_PATTERN)
    llm_mode: LlmMode | None = None
    retention_days: int | None = Field(None, ge=30, le=3650)


class OrgOut(BaseModel):
    id: str
    name: str
    slug: str
    region: Region
    plan: Literal["free", "starter", "pro", "enterprise"]
    default_locale: str
    llm_mode: LlmMode
    retention_days: int
    created_at: datetime


class OrgListOut(BaseModel):
    data: list[OrgOut]


class MemberListOut(BaseModel):
    data: list[MembershipOut]
    next_cursor: str | None


class InvitationIn(Strict):
    email: EmailStr
    role: Literal["admin", "builder", "reviewer", "viewer"]


class InvitationOut(BaseModel):
    id: str
    email: str
    role: Role
    expires_at: datetime


class RolePatchIn(Strict):
    role: Role


# ── API keys ────────────────────────────────────────────────────────
class ApiKeyIn(Strict):
    name: str = Field(min_length=1, max_length=120)
    scopes: list[str] = Field(min_length=1, max_length=16)
    expires_at: datetime | None = None


class ApiKeyOut(BaseModel):
    id: str
    name: str
    prefix: str
    scopes: list[str]
    created_by: str | None
    created_at: datetime
    last_used_at: datetime | None
    expires_at: datetime | None


class ApiKeyCreatedOut(ApiKeyOut):
    secret: str = Field(description="Shown once; store it now")
