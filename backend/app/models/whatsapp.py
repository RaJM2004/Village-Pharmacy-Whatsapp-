from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin


class WhatsAppAccount(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "whatsapp_accounts"

    pharmacy_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    phone_number_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    business_account_id: Mapped[str] = mapped_column(String(128), nullable=False)
    display_phone_number: Mapped[str] = mapped_column(String(32), nullable=False)
    encrypted_access_token: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    encrypted_app_secret: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verify_token: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class WhatsAppTemplate(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "whatsapp_templates"
    __table_args__ = (
        UniqueConstraint("pharmacy_id", "name", "language", name="uq_wa_template_name_lang"),
    )

    pharmacy_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    category: Mapped[str] = mapped_column(String(64), default="UTILITY", nullable=False)
    language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    body_text: Mapped[str] = mapped_column(Text, nullable=False)
    approval_status: Mapped[str] = mapped_column(String(32), default="approved", nullable=False)


class Conversation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "conversations"
    __table_args__ = (
        UniqueConstraint("pharmacy_id", "customer_id", name="uq_conversation_pharmacy_customer"),
    )

    pharmacy_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    channel: Mapped[str] = mapped_column(String(32), default="whatsapp", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    last_customer_message_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    current_order_id: Mapped[Optional[UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="SET NULL"), nullable=True
    )
    session_state: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONType, nullable=True)


class WhatsAppMessage(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "whatsapp_messages"
    __table_args__ = (
        Index("ix_wa_messages_conversation_created", "conversation_id", "created_at"),
    )

    pharmacy_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    conversation_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False
    )
    wa_message_id: Mapped[Optional[str]] = mapped_column(String(128), unique=True, nullable=True)
    direction: Mapped[str] = mapped_column(String(16), nullable=False)  # inbound | outbound
    message_type: Mapped[str] = mapped_column(String(32), default="text", nullable=False)
    content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    media_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    interactive_payload: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONType, nullable=True)
    delivery_status: Mapped[str] = mapped_column(String(32), default="sent", nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(default=0, nullable=False)
