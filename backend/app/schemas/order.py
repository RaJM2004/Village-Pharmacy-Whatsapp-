from datetime import datetime
from decimal import Decimal
from typing import Any, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class CustomerAddressCreate(BaseModel):
    label: str = "Home"
    address_line1: str
    address_line2: Optional[str] = None
    landmark: Optional[str] = None
    city: str
    state: str
    postal_code: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    is_default: bool = False


class CustomerAddressOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    customer_id: UUID
    label: str
    address_line1: str
    address_line2: Optional[str] = None
    landmark: Optional[str] = None
    city: str
    state: str
    postal_code: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    is_default: bool


class CustomerCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    phone: str = Field(min_length=8, max_length=32)
    whatsapp_wa_id: Optional[str] = None
    email: Optional[EmailStr] = None
    preferred_language: str = "en"
    whatsapp_opt_in: bool = True
    refill_reminder_consent: bool = False
    notes: Optional[str] = None


class CustomerUpdate(BaseModel):
    full_name: Optional[str] = None
    email: Optional[EmailStr] = None
    preferred_language: Optional[str] = None
    whatsapp_opt_in: Optional[bool] = None
    refill_reminder_consent: Optional[bool] = None
    notes: Optional[str] = None


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pharmacy_id: UUID
    full_name: str
    phone: str
    whatsapp_wa_id: Optional[str] = None
    email: Optional[str] = None
    preferred_language: str
    whatsapp_opt_in: bool
    refill_reminder_consent: bool
    notes: Optional[str] = None
    addresses: List[CustomerAddressOut] = Field(default_factory=list)
    created_at: datetime


class PrescriptionItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    extracted_name: str
    extracted_strength: Optional[str] = None
    extracted_dosage: Optional[str] = None
    extracted_quantity: Optional[int] = None
    matched_medicine_id: Optional[UUID] = None
    confidence_score: Optional[float] = None
    is_uncertain: bool
    pharmacist_approved: Optional[bool] = None


class PrescriptionReviewRequest(BaseModel):
    decision: str = Field(pattern="^(Approved|Rejected|Additional Information Required)$")
    notes: Optional[str] = None
    approved_item_ids: Optional[List[UUID]] = None


class PrescriptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pharmacy_id: UUID
    customer_id: UUID
    order_id: Optional[UUID] = None
    file_name: str
    mime_type: str
    status: str
    ocr_raw_text: Optional[str] = None
    ocr_structured_data: Optional[dict[str, Any]] = None
    doctor_name: Optional[str] = None
    doctor_registration_no: Optional[str] = None
    verified_by_user_id: Optional[UUID] = None
    verified_at: Optional[datetime] = None
    review_notes: Optional[str] = None
    items: List[PrescriptionItemOut] = Field(default_factory=list)
    created_at: datetime


class OrderItemInput(BaseModel):
    medicine_id: UUID
    quantity: int = Field(gt=0)


class OrderCreate(BaseModel):
    customer_id: UUID
    source: str = "dashboard"
    fulfillment_type: str = Field(default="delivery", pattern="^(delivery|pickup)$")
    delivery_address_id: Optional[UUID] = None
    discount_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    delivery_charge: Decimal = Field(default=Decimal("0.00"), ge=0)
    notes: Optional[str] = None
    items: List[OrderItemInput] = Field(min_length=1)


class OrderStatusUpdate(BaseModel):
    status: str
    comment: Optional[str] = None


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    medicine_id: UUID
    batch_id: Optional[UUID] = None
    medicine_name: str
    quantity: int
    unit_mrp: Decimal
    unit_price: Decimal
    gst_rate: Decimal
    gst_amount: Decimal
    line_total: Decimal
    requires_prescription: bool


class OrderEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    previous_status: Optional[str] = None
    new_status: str
    comment: Optional[str] = None
    created_at: datetime


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pharmacy_id: UUID
    customer_id: UUID
    order_number: str
    source: str
    fulfillment_type: str
    status: str
    requires_prescription: bool
    pharmacist_approved: bool
    customer_confirmed: bool
    stock_reserved: bool
    delivery_address_snapshot: Optional[dict[str, Any]] = None
    subtotal_amount: Decimal
    discount_amount: Decimal
    tax_amount: Decimal
    delivery_charge: Decimal
    total_amount: Decimal
    notes: Optional[str] = None
    items: List[OrderItemOut] = Field(default_factory=list)
    events: List[OrderEventOut] = Field(default_factory=list)
    created_at: datetime
