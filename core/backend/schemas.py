"""Request and response shapes for the core API."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from core.backend.models import DATE_FORMATS, TAX_MODES, WEEK_DAYS

DateFormat = Literal["DD/MM/YYYY", "MM/DD/YYYY", "YYYY-MM-DD", "DD-MM-YYYY", "DD.MM.YYYY"]
TaxMode = Literal["inclusive", "exclusive"]
WeekDay = Literal["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
assert set(DateFormat.__args__) == set(DATE_FORMATS)  # keep in sync with models
assert set(TaxMode.__args__) == set(TAX_MODES)
assert set(WeekDay.__args__) == set(WEEK_DAYS)


class Email(BaseModel):
    email: str = Field(min_length=3, max_length=320)

    @field_validator("email")
    @classmethod
    def normalise_email(cls, value: str) -> str:
        value = value.strip().lower()
        if "@" not in value or value.startswith("@") or value.endswith("@"):
            raise ValueError("Enter a valid email address.")
        return value


# ---------- Auth ----------


class LoginRequest(Email):
    password: str = Field(min_length=1, max_length=200)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=500)


class NewPassword(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    password: str = Field(min_length=8, max_length=200, description="At least 8 characters")


class ForgotPasswordRequest(Email):
    pass


class Message(BaseModel):
    message: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    role: str
    store_id: uuid.UUID | None
    is_active: bool


class PermissionsOut(BaseModel):
    can_upload: bool
    can_use_whatsapp: bool
    can_approve: bool


class MeOut(UserOut):
    store_name: str | None
    apps: list[str] = Field(description="Apps this user can open (on for the store and given)")
    permissions: PermissionsOut


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Access token lifetime in seconds")
    user: UserOut


# ---------- Stores ----------


class StoreSettings(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    country: str = Field(min_length=2, max_length=2, description="ISO code, e.g. PK")
    currency: str = Field(min_length=3, max_length=3, description="ISO code, e.g. PKR")
    timezone: str = Field(default="Asia/Karachi", max_length=64)
    date_format: DateFormat = "DD/MM/YYYY"
    tax_mode: TaxMode = "inclusive"
    week_start: WeekDay = "monday"

    @field_validator("country", "currency")
    @classmethod
    def upper(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("timezone")
    @classmethod
    def known_timezone(cls, value: str) -> str:
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("Unknown time zone, e.g. Asia/Karachi.") from exc
        return value


class StoreUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    country: str | None = Field(default=None, min_length=2, max_length=2)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    timezone: str | None = Field(default=None, max_length=64)
    date_format: DateFormat | None = None
    tax_mode: TaxMode | None = None
    week_start: WeekDay | None = None

    @field_validator("country", "currency")
    @classmethod
    def upper(cls, value: str | None) -> str | None:
        return value.strip().upper() if value else value

    @field_validator("timezone")
    @classmethod
    def known_timezone(cls, value: str | None) -> str | None:
        return StoreSettings.known_timezone(value) if value else value


class StoreOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    country: str
    currency: str
    timezone: str
    date_format: str
    tax_mode: str
    week_start: str
    status: str
    suspended_at: datetime | None
    created_at: datetime


class StoreDetailOut(StoreOut):
    branch_count: int
    user_count: int


class Switch(BaseModel):
    enabled: bool


class FeatureSwitchOut(BaseModel):
    key: str
    label: str
    enabled: bool
    default: bool


class AppSwitchOut(BaseModel):
    key: str
    label: str
    enabled: bool
    default: bool
    features: list[FeatureSwitchOut]


# ---------- Branches and users ----------


class BranchIn(BaseModel):
    code: str = Field(min_length=1, max_length=50, description="Must match the code in POS files")
    name: str = Field(min_length=1, max_length=200)

    @field_validator("code")
    @classmethod
    def clean_code(cls, value: str) -> str:
        return value.strip().upper()


class BranchUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=50)
    name: str | None = Field(default=None, min_length=1, max_length=200)

    @field_validator("code")
    @classmethod
    def clean_code(cls, value: str | None) -> str | None:
        return value.strip().upper() if value else value


class BranchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str


class InviteUserIn(Email):
    full_name: str = Field(min_length=1, max_length=200)
    role: Literal["store_admin", "staff"] = "staff"


class StoreAdminInviteIn(Email):
    full_name: str = Field(min_length=1, max_length=200)


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    role: Literal["store_admin", "staff"] | None = None
    is_active: bool | None = None


class StoreUserOut(UserOut):
    status: Literal["active", "invited", "inactive"]
    created_at: datetime


class UserAccessIn(BaseModel):
    apps: list[str] = []
    branch_ids: list[uuid.UUID] = []
    can_upload: bool = False
    can_use_whatsapp: bool = False
    can_approve: bool = False


class UserAccessOut(UserAccessIn):
    user_id: uuid.UUID
    role: str
    note: str | None = None


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    store_id: uuid.UUID | None
    user_id: uuid.UUID | None
    user_email: str | None = None
    action: str
    details: dict
    created_at: datetime


# ---------- POS webhook ----------


class WebhookKeyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    key_id: str
    created_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None


class WebhookKeyCreated(WebhookKeyOut):
    secret: str = Field(description="Shown once. The POS signs requests with it.")
    endpoint: str = Field(description="Path to send sales to")


class WebhookEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    received_at: datetime
    bills_count: int
    is_test: bool
    status: str
    attempts: int
    accepted: int
    duplicates: int
    rejected: list[dict]
    error: str | None
    processed_at: datetime | None


class WebhookStatusOut(BaseModel):
    enabled: bool = Field(description="False when the server has no WEBHOOK_SIGNING_SECRET")
    key: WebhookKeyOut | None
    endpoint: str
    connected: bool = Field(description="A key exists and at least one sale was received")
    last_sale_at: datetime | None
    events_today: int
    problems: list[WebhookEventOut] = Field(description="Recent failed or rejected events")
