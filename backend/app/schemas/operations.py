from datetime import date, datetime, time
from decimal import Decimal
from typing import Any, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class InvoiceItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    medicine_id: UUID
    batch_number: Optional[str] = None
    medicine_name: str
    hsn_code: Optional[str] = None
    quantity: int
    mrp: Decimal
    selling_price: Decimal
    gst_rate: Decimal
    gst_amount: Decimal
    line_total: Decimal


class InvoiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pharmacy_id: UUID
    order_id: UUID
    customer_id: UUID
    invoice_number: str
    is_estimate: bool
    subtotal_amount: Decimal
    discount_amount: Decimal
    gst_amount: Decimal
    delivery_charge: Decimal
    total_amount: Decimal
    payment_status: str
    issued_at: datetime
    items: List[InvoiceItemOut] = Field(default_factory=list)


class PaymentInitiateRequest(BaseModel):
    order_id: UUID
    payment_method: str = Field(default="upi", pattern="^(upi|card|netbanking|payment_link|cod)$")


class PaymentVerifyRequest(BaseModel):
    payment_id: UUID
    provider_order_id: str
    provider_payment_id: str
    provider_signature: str


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pharmacy_id: UUID
    order_id: UUID
    invoice_id: Optional[UUID] = None
    provider: str
    payment_method: str
    provider_order_id: Optional[str] = None
    provider_payment_id: Optional[str] = None
    payment_link_url: Optional[str] = None
    amount: Decimal
    currency: str
    status: str
    verified_via_webhook: bool
    created_at: datetime


class RefundRequest(BaseModel):
    payment_id: UUID
    amount: Decimal = Field(gt=0)
    reason: str = Field(min_length=3)


class RefundOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    payment_id: UUID
    amount: Decimal
    reason: str
    status: str
    created_at: datetime


class BookingSlotCreate(BaseModel):
    slot_date: date
    start_time: time
    end_time: time
    slot_type: str = Field(default="delivery", pattern="^(delivery|pickup)$")
    max_capacity: int = Field(default=5, gt=0)


class BookingSlotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pharmacy_id: UUID
    slot_date: date
    start_time: time
    end_time: time
    slot_type: str
    max_capacity: int
    booked_count: int
    is_active: bool


class BookingItemInput(BaseModel):
    medicine_id: Optional[UUID] = None
    medicine_name: str
    quantity: int = Field(gt=0)


class BookingCreate(BaseModel):
    customer_id: UUID
    slot_id: Optional[UUID] = None
    booking_type: str = Field(default="scheduled_delivery", pattern="^(scheduled_delivery|scheduled_pickup|repeat_refill)$")
    scheduled_date: date
    time_slot_label: str
    delivery_address: Optional[dict[str, Any]] = None
    is_repeat_refill: bool = False
    refill_interval_days: Optional[int] = None
    notes: Optional[str] = None
    items: List[BookingItemInput] = Field(min_length=1)


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pharmacy_id: UUID
    customer_id: UUID
    slot_id: Optional[UUID] = None
    order_id: Optional[UUID] = None
    booking_code: str
    booking_type: str
    scheduled_date: date
    time_slot_label: str
    delivery_address: Optional[dict[str, Any]] = None
    status: str
    estimated_amount: Decimal
    is_repeat_refill: bool
    requires_pharmacist_review: bool
    created_at: datetime


class DeliveryPartnerCreate(BaseModel):
    full_name: str
    phone: str
    partner_type: str = Field(default="pharmacy_staff", pattern="^(pharmacy_staff|third_party)$")
    vehicle_number: Optional[str] = None


class DeliveryPartnerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pharmacy_id: UUID
    full_name: str
    phone: str
    partner_type: str
    vehicle_number: Optional[str] = None
    is_available: bool
    is_active: bool


class DeliveryAssignRequest(BaseModel):
    order_id: UUID
    partner_id: Optional[UUID] = None
    delivery_charge: Decimal = Field(default=Decimal("0.00"), ge=0)
    delivery_notes: Optional[str] = None


class DeliveryStatusUpdate(BaseModel):
    status: str = Field(pattern="^(assigned|picked_up|dispatched|out_for_delivery|delivered|failed)$")
    recipient_name: Optional[str] = None
    proof_of_delivery_url: Optional[str] = None
    delivery_notes: Optional[str] = None


class DeliveryAssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pharmacy_id: UUID
    order_id: UUID
    partner_id: Optional[UUID] = None
    delivery_address: dict[str, Any]
    delivery_charge: Decimal
    status: str
    pickup_confirmed_at: Optional[datetime] = None
    dispatched_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    proof_of_delivery_url: Optional[str] = None
    recipient_name: Optional[str] = None
    delivery_notes: Optional[str] = None
    created_at: datetime


class WhatsAppSendRequest(BaseModel):
    customer_id: UUID
    message_type: str = Field(default="text", pattern="^(text|template|interactive)$")
    content: str
    template_name: Optional[str] = None


class WhatsAppMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    conversation_id: UUID
    wa_message_id: Optional[str] = None
    direction: str
    message_type: str
    content: Optional[str] = None
    media_url: Optional[str] = None
    delivery_status: str
    created_at: datetime


class AIChatRequest(BaseModel):
    message: str = Field(min_length=1)
    customer_id: Optional[UUID] = None
    conversation_id: Optional[UUID] = None
    language: str = "en"


class AIChatResponse(BaseModel):
    intent: str
    reply_text: str
    extracted_items: List[dict[str, Any]] = Field(default_factory=list)
    matched_medicines: List[dict[str, Any]] = Field(default_factory=list)
    estimated_bill: Optional[dict[str, Any]] = None
    requires_prescription: bool = False
    requires_pharmacist_review: bool = False
    safety_notice: Optional[str] = None
