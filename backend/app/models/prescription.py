from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin


class Prescription(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "prescriptions"
    __table_args__ = (
        Index("ix_prescriptions_pharmacy_status", "pharmacy_id", "status"),
        Index("ix_prescriptions_customer", "customer_id"),
    )

    pharmacy_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False
    )
    order_id: Mapped[Optional[UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="SET NULL"), nullable=True
    )
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), default="image/jpeg", nullable=False)
    status: Mapped[str] = mapped_column(String(48), default="Uploaded", nullable=False)
    ocr_raw_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ocr_structured_data: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONType, nullable=True)
    doctor_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    doctor_registration_no: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    prescription_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    retention_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_by_user_id: Mapped[Optional[UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    review_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    items: Mapped[list["PrescriptionItem"]] = relationship(
        back_populates="prescription", cascade="all, delete-orphan"
    )
    reviews: Mapped[list["PrescriptionReview"]] = relationship(
        back_populates="prescription", cascade="all, delete-orphan"
    )


class PrescriptionItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "prescription_items"

    prescription_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("prescriptions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    extracted_name: Mapped[str] = mapped_column(String(255), nullable=False)
    extracted_strength: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    extracted_dosage: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    extracted_quantity: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    matched_medicine_id: Mapped[Optional[UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("medicines.id", ondelete="SET NULL"), nullable=True
    )
    confidence_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_uncertain: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    pharmacist_approved: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)

    prescription: Mapped["Prescription"] = relationship(back_populates="items")


class PrescriptionReview(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "prescription_reviews"

    pharmacy_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    prescription_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("prescriptions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reviewer_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    previous_status: Mapped[str] = mapped_column(String(48), nullable=False)
    new_status: Mapped[str] = mapped_column(String(48), nullable=False)
    decision: Mapped[str] = mapped_column(String(48), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    prescription: Mapped["Prescription"] = relationship(back_populates="reviews")
