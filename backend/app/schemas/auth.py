from datetime import datetime
from typing import Any, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    phone: Optional[str] = None
    full_name: str
    is_active: bool
    is_verified: bool
    default_pharmacy_id: Optional[UUID] = None
    roles: List[str] = Field(default_factory=list)
    created_at: datetime


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=200)
    phone: Optional[str] = None
    role: str = "pharmacy_owner"
    pharmacy_name: Optional[str] = None
    drug_license_number: Optional[str] = None
    address_line1: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    postal_code: Optional[str] = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


class PharmacyCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    slug: Optional[str] = None
    phone: str = Field(min_length=8, max_length=32)
    email: Optional[EmailStr] = None
    address_line1: str
    address_line2: Optional[str] = None
    city: str
    state: str
    postal_code: str
    country: str = "India"
    drug_license_number: str
    gstin: Optional[str] = None
    operating_hours: Optional[dict[str, Any]] = None
    delivery_radius_km: float = 5.0


class PharmacyUpdate(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    address_line1: Optional[str] = None
    address_line2: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    postal_code: Optional[str] = None
    drug_license_number: Optional[str] = None
    gstin: Optional[str] = None
    operating_hours: Optional[dict[str, Any]] = None
    delivery_radius_km: Optional[float] = None
    is_active: Optional[bool] = None


class PharmacyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    owner_user_id: Optional[UUID] = None
    phone: str
    email: Optional[str] = None
    address_line1: str
    address_line2: Optional[str] = None
    city: str
    state: str
    postal_code: str
    country: str
    drug_license_number: str
    gstin: Optional[str] = None
    operating_hours: Optional[dict[str, Any]] = None
    delivery_radius_km: float
    is_active: bool
    created_at: datetime


class StaffCreateRequest(BaseModel):
    email: EmailStr
    full_name: str
    phone: Optional[str] = None
    password: str = Field(min_length=8)
    staff_role: str = Field(pattern="^(pharmacist|pharmacy_staff|delivery_partner|pharmacy_owner)$")
    pharmacist_registration_number: Optional[str] = None
    is_licensed_pharmacist: bool = False
    notes: Optional[str] = None


class StaffOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pharmacy_id: UUID
    user_id: UUID
    staff_role: str
    pharmacist_registration_number: Optional[str] = None
    is_licensed_pharmacist: bool
    is_active: bool
    notes: Optional[str] = None
    user_email: Optional[str] = None
    user_name: Optional[str] = None
