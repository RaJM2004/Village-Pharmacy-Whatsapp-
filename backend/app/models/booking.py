from datetime import date, time
from decimal import Decimal
from typing import Any, Optional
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
    Time,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin


class BookingSlot(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "booking_slots"
    __table_args__ = (
        UniqueConstraint(
            "pharmacy_id", "slot_date", "start_time", "slot_type", name="uq_booking_slot_unique"
        ),
        CheckConstraint("booked_count <= max_capacity", name="ck_slot_not_overbooked"),
    )

    pharmacy_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    slot_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    slot_type: Mapped[str] = mapped_column(String(32), default="delivery", nullable=False)
    max_capacity: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    booked_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Booking(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "bookings"
    __table_args__ = (
        UniqueConstraint("pharmacy_id", "booking_code", name="uq_booking_pharmacy_code"),
        Index("ix_bookings_pharmacy_date", "pharmacy_id", "scheduled_date"),
    )

    pharmacy_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    slot_id: Mapped[Optional[UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("booking_slots.id", ondelete="SET NULL"), nullable=True
    )
    order_id: Mapped[Optional[UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="SET NULL"), nullable=True
    )
    booking_code: Mapped[str] = mapped_column(String(64), nullable=False)
    booking_type: Mapped[str] = mapped_column(String(32), default="scheduled_delivery", nullable=False)
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False)
    time_slot_label: Mapped[str] = mapped_column(String(64), nullable=False)
    delivery_address: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONType, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="scheduled", nullable=False)
    estimated_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    is_repeat_refill: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    refill_interval_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    requires_pharmacist_review: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    items: Mapped[list["BookingItem"]] = relationship(
        back_populates="booking", cascade="all, delete-orphan"
    )


class BookingItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "booking_items"

    booking_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("bookings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    medicine_id: Mapped[Optional[UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("medicines.id", ondelete="SET NULL"), nullable=True
    )
    medicine_name: Mapped[str] = mapped_column(String(255), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)

    booking: Mapped["Booking"] = relationship(back_populates="items")
