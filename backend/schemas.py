from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class LoginRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=8)


class LoginResponse(BaseModel):
    access_token: str
    expires_in: int
    must_change_password: bool = False


class AdminCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    display_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)


class AdminPasswordChange(BaseModel):
    current_password: str = Field(min_length=8, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class AdminAccountResponse(BaseModel):
    id: str
    username: str
    display_name: str
    is_primary: bool
    password_changed: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TenantRegistrationRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    room_number: str = Field(min_length=1, max_length=20)
    id_number: str = Field(min_length=3, max_length=50)
    phone: str = Field(min_length=9, max_length=20)


class TenantLoginRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=4, max_length=128)


class TenantPasswordChange(BaseModel):
    current_password: str = Field(min_length=4, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class NoticeCreate(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    body: str = Field(min_length=2, max_length=2000)
    audience: Literal["all", "tenants"] = "all"


class TenantMessageCreate(BaseModel):
    kind: Literal["review", "complaint"]
    subject: str = Field(min_length=2, max_length=120)
    message: str = Field(min_length=2, max_length=2000)


class TenantMessageResponse(BaseModel):
    id: str
    tenant_name: str
    room_number: str
    kind: Literal["review", "complaint"]
    subject: str
    message: str
    status: Literal["new", "resolved"]
    created_at: datetime


class NoticeResponse(BaseModel):
    id: str
    title: str
    body: str
    audience: Literal["all", "tenants"]
    created_at: datetime


class TenantCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=9, max_length=20)
    id_number: str = Field(min_length=3, max_length=50)
    email: str = Field(default="", max_length=320)
    room_number: str = Field(min_length=1, max_length=20)
    move_in_date: date
    rent_amount: int = Field(gt=0)
    terms_accepted: bool = False

    @field_validator("full_name", "id_number", "room_number")
    @classmethod
    def trim(cls, value: str) -> str:
        return value.strip()


class TenantRelease(BaseModel):
    move_out_date: date


class ChargeCreate(BaseModel):
    tenant_id: str
    period: str = Field(pattern=r"^\d{4}-\d{2}$")
    amount: int = Field(gt=0)
    due_date: date


class TermsAccept(BaseModel):
    tenant_id: str


class RoomResponse(BaseModel):
    id: str
    number: str
    rent_amount: int
    status: Literal["available", "occupied", "maintenance"]
    has_bathroom: bool
    has_washroom: bool


class TenantResponse(BaseModel):
    id: str
    full_name: str
    phone: str
    id_number: str
    email: str
    room_number: str
    move_in_date: date
    move_out_date: Optional[date]
    rent_amount: int
    status: Literal["active", "released"]
    terms_accepted_at: Optional[datetime]
    account_approved: bool = False


class ChargeResponse(BaseModel):
    id: str
    tenant_id: str
    tenant_name: str
    room_number: str
    period: str
    amount: int
    due_date: date
    status: Literal["pending", "paid", "overdue"]
    mpesa_receipt: str


class DashboardResponse(BaseModel):
    total_rooms: int
    available_rooms: int
    occupied_rooms: int
    active_tenants: int
    outstanding_amount: int
    overdue_charges: int
