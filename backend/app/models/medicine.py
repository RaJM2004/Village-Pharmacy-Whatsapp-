from datetime import date
from decimal import Decimal
from typing import Optional
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class MedicineCategory(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "medicine_categories"
    __table_args__ = (
        UniqueConstraint("pharmacy_id", "name", name="uq_medicine_category_pharmacy_name"),
    )

    pharmacy_id: Mapped[Optional[UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class Medicine(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "medicines"
    __table_args__ = (
        UniqueConstraint("pharmacy_id", "sku", name="uq_medicine_pharmacy_sku"),
        Index("ix_medicines_pharmacy_name", "pharmacy_id", "name"),
        Index("ix_medicines_pharmacy_generic", "pharmacy_id", "generic_name"),
        Index("ix_medicines_pharmacy_barcode", "pharmacy_id", "barcode"),
    )

    pharmacy_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category_id: Mapped[Optional[UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("medicine_categories.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    generic_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    brand_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    composition: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    strength: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    dosage_form: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    manufacturer: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    sku: Mapped[str] = mapped_column(String(100), nullable=False)
    barcode: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    hsn_code: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    gst_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("12.00"), nullable=False)
    prescription_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    schedule_classification: Mapped[str] = mapped_column(String(32), default="OTC", nullable=False)
    mrp: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    purchase_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    selling_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    min_stock_level: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    image_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    category: Mapped[Optional["MedicineCategory"]] = relationship()
    batches: Mapped[list["MedicineBatch"]] = relationship(
        back_populates="medicine", cascade="all, delete-orphan"
    )


class MedicineBatch(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "medicine_batches"
    __table_args__ = (
        UniqueConstraint("pharmacy_id", "medicine_id", "batch_number", name="uq_pharmacy_medicine_batch"),
        CheckConstraint("available_quantity >= 0", name="ck_batch_available_non_negative"),
        CheckConstraint("reserved_quantity >= 0", name="ck_batch_reserved_non_negative"),
        CheckConstraint("purchase_quantity >= 0", name="ck_batch_purchase_non_negative"),
        Index("ix_batches_pharmacy_expiry", "pharmacy_id", "expiry_date"),
        Index("ix_batches_medicine_expiry", "medicine_id", "expiry_date"),
    )

    pharmacy_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    medicine_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False, index=True
    )
    supplier_id: Mapped[Optional[UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True
    )
    batch_number: Mapped[str] = mapped_column(String(100), nullable=False)
    manufacturing_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    purchase_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    available_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    reserved_quantity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    purchase_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    mrp: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    selling_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    medicine: Mapped["Medicine"] = relationship(back_populates="batches")
