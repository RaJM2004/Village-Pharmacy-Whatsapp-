from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class CategoryCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: Optional[str] = None


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pharmacy_id: Optional[UUID] = None
    name: str
    description: Optional[str] = None


class MedicineCreate(BaseModel):
    category_id: Optional[UUID] = None
    name: str = Field(min_length=2, max_length=255)
    generic_name: Optional[str] = None
    brand_name: Optional[str] = None
    composition: Optional[str] = None
    strength: Optional[str] = None
    dosage_form: Optional[str] = None
    manufacturer: Optional[str] = None
    sku: str = Field(min_length=2, max_length=100)
    barcode: Optional[str] = None
    hsn_code: Optional[str] = None
    gst_rate: Decimal = Decimal("12.00")
    prescription_required: bool = False
    schedule_classification: str = "OTC"
    mrp: Decimal = Field(gt=0)
    purchase_price: Decimal = Field(ge=0)
    selling_price: Decimal = Field(gt=0)
    min_stock_level: int = Field(default=10, ge=0)
    image_url: Optional[str] = None
    description: Optional[str] = None


class MedicineUpdate(BaseModel):
    category_id: Optional[UUID] = None
    name: Optional[str] = None
    generic_name: Optional[str] = None
    brand_name: Optional[str] = None
    composition: Optional[str] = None
    strength: Optional[str] = None
    dosage_form: Optional[str] = None
    manufacturer: Optional[str] = None
    barcode: Optional[str] = None
    hsn_code: Optional[str] = None
    gst_rate: Optional[Decimal] = None
    prescription_required: Optional[bool] = None
    schedule_classification: Optional[str] = None
    mrp: Optional[Decimal] = None
    purchase_price: Optional[Decimal] = None
    selling_price: Optional[Decimal] = None
    min_stock_level: Optional[int] = None
    image_url: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class MedicineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pharmacy_id: UUID
    category_id: Optional[UUID] = None
    name: str
    generic_name: Optional[str] = None
    brand_name: Optional[str] = None
    composition: Optional[str] = None
    strength: Optional[str] = None
    dosage_form: Optional[str] = None
    manufacturer: Optional[str] = None
    sku: str
    barcode: Optional[str] = None
    hsn_code: Optional[str] = None
    gst_rate: Decimal
    prescription_required: bool
    schedule_classification: str
    mrp: Decimal
    purchase_price: Decimal
    selling_price: Decimal
    min_stock_level: int
    image_url: Optional[str] = None
    description: Optional[str] = None
    is_active: bool
    total_available: int = 0
    total_reserved: int = 0
    created_at: datetime


class BatchCreate(BaseModel):
    medicine_id: UUID
    supplier_id: Optional[UUID] = None
    batch_number: str = Field(min_length=1, max_length=100)
    manufacturing_date: Optional[date] = None
    expiry_date: date
    purchase_quantity: int = Field(gt=0)
    purchase_price: Decimal = Field(ge=0)
    mrp: Decimal = Field(gt=0)
    selling_price: Decimal = Field(gt=0)


class BatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pharmacy_id: UUID
    medicine_id: UUID
    supplier_id: Optional[UUID] = None
    batch_number: str
    manufacturing_date: Optional[date] = None
    expiry_date: date
    purchase_quantity: int
    available_quantity: int
    reserved_quantity: int
    purchase_price: Decimal
    mrp: Decimal
    selling_price: Decimal
    is_active: bool
    medicine_name: Optional[str] = None


class StockAdjustmentRequest(BaseModel):
    medicine_id: UUID
    batch_id: Optional[UUID] = None
    quantity_delta: int
    transaction_type: str = Field(pattern="^(stock_in|stock_out|adjustment|expired_writeoff)$")
    notes: Optional[str] = None

    @field_validator("quantity_delta")
    @classmethod
    def check_non_zero(cls, v: int) -> int:
        if v == 0:
            raise ValueError("quantity_delta must not be zero")
        return v


class InventorySummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pharmacy_id: UUID
    medicine_id: UUID
    medicine_name: Optional[str] = None
    sku: Optional[str] = None
    min_stock_level: int = 10
    total_available: int
    total_reserved: int
    valuation_amount: Decimal
    is_low_stock: bool = False


class InventoryTransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pharmacy_id: UUID
    medicine_id: UUID
    batch_id: Optional[UUID] = None
    transaction_type: str
    quantity_delta: int
    balance_after: int
    reference_type: Optional[str] = None
    reference_id: Optional[UUID] = None
    notes: Optional[str] = None
    created_at: datetime


class SupplierCreate(BaseModel):
    name: str
    company_name: str
    contact_person: Optional[str] = None
    phone: str
    email: Optional[EmailStr] = None
    address: Optional[str] = None
    gstin: Optional[str] = None
    license_details: Optional[str] = None


class SupplierUpdate(BaseModel):
    name: Optional[str] = None
    company_name: Optional[str] = None
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    address: Optional[str] = None
    gstin: Optional[str] = None
    license_details: Optional[str] = None
    is_active: Optional[bool] = None


class SupplierOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pharmacy_id: UUID
    name: str
    company_name: str
    contact_person: Optional[str] = None
    phone: str
    email: Optional[str] = None
    address: Optional[str] = None
    gstin: Optional[str] = None
    license_details: Optional[str] = None
    outstanding_balance: Decimal
    is_active: bool


class PurchaseOrderItemInput(BaseModel):
    medicine_id: UUID
    batch_number: str
    manufacturing_date: Optional[date] = None
    expiry_date: date
    quantity: int = Field(gt=0)
    purchase_price: Decimal = Field(ge=0)
    mrp: Decimal = Field(gt=0)
    selling_price: Decimal = Field(gt=0)


class PurchaseOrderCreate(BaseModel):
    supplier_id: UUID
    invoice_number: Optional[str] = None
    order_date: date
    notes: Optional[str] = None
    items: List[PurchaseOrderItemInput] = Field(min_length=1)


class PurchaseOrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    medicine_id: UUID
    batch_number: str
    manufacturing_date: Optional[date] = None
    expiry_date: date
    quantity: int
    received_quantity: int
    purchase_price: Decimal
    mrp: Decimal
    selling_price: Decimal
    line_total: Decimal


class PurchaseOrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pharmacy_id: UUID
    supplier_id: UUID
    po_number: str
    invoice_number: Optional[str] = None
    status: str
    order_date: date
    received_date: Optional[date] = None
    total_amount: Decimal
    paid_amount: Decimal
    payment_status: str
    notes: Optional[str] = None
    items: List[PurchaseOrderItemOut] = Field(default_factory=list)


class PurchasePaymentRequest(BaseModel):
    amount: Decimal = Field(gt=0)
