from typing import Any, Optional
from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, Index, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin


class Pharmacy(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "pharmacies"

    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    owner_user_id: Mapped[Optional[UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    phone: Mapped[str] = mapped_column(String(32), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    address_line1: Mapped[str] = mapped_column(String(255), nullable=False)
    address_line2: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    city: Mapped[str] = mapped_column(String(120), nullable=False)
    state: Mapped[str] = mapped_column(String(120), nullable=False)
    postal_code: Mapped[str] = mapped_column(String(20), nullable=False)
    country: Mapped[str] = mapped_column(String(80), default="India", nullable=False)
    drug_license_number: Mapped[str] = mapped_column(String(255), nullable=False)
    gstin: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    operating_hours: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONType, nullable=True)
    delivery_radius_km: Mapped[float] = mapped_column(default=5.0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    staff_members: Mapped[list["PharmacyStaff"]] = relationship(
        back_populates="pharmacy", cascade="all, delete-orphan"
    )


class PharmacyStaff(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "pharmacy_staff"
    __table_args__ = (
        UniqueConstraint("pharmacy_id", "user_id", name="uq_pharmacy_staff_user"),
        Index("ix_pharmacy_staff_pharmacy_role", "pharmacy_id", "staff_role"),
    )

    pharmacy_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    staff_role: Mapped[str] = mapped_column(String(64), nullable=False)
    pharmacist_registration_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    is_licensed_pharmacist: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    pharmacy: Mapped["Pharmacy"] = relationship(back_populates="staff_members")


class PharmacyPaymentGateway(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "pharmacy_payment_gateways"

    pharmacy_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    provider: Mapped[str] = mapped_column(String(48), default="razorpay", nullable=False)
    mode: Mapped[str] = mapped_column(String(16), default="test", nullable=False)
    key_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    encrypted_key_secret: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    encrypted_webhook_secret: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    upi_vpa: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    cod_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
