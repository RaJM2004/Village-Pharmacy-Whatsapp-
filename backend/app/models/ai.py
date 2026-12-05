from typing import Any, Optional
from uuid import UUID

from sqlalchemy import ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin


class AIInteraction(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "ai_interactions"
    __table_args__ = (Index("ix_ai_interactions_pharmacy_created", "pharmacy_id", "created_at"),)

    pharmacy_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[Optional[UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="SET NULL"), nullable=True
    )
    conversation_id: Mapped[Optional[UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("conversations.id", ondelete="SET NULL"), nullable=True
    )
    agent_name: Mapped[str] = mapped_column(String(100), nullable=False)
    user_input: Mapped[str] = mapped_column(Text, nullable=False)
    structured_output: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONType, nullable=True)
    response_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    requires_pharmacist_review: Mapped[bool] = mapped_column(default=False, nullable=False)


class AITask(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "ai_tasks"

    pharmacy_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    task_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    reference_id: Mapped[Optional[UUID]] = mapped_column(Uuid(as_uuid=True), nullable=True)
    input_payload: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONType, nullable=True)
    result_payload: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONType, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class CustomerPreference(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "customer_preferences"

    pharmacy_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    preferred_language: Mapped[str] = mapped_column(String(32), default="en", nullable=False)
    preferred_fulfillment: Mapped[str] = mapped_column(String(32), default="delivery", nullable=False)
    accessibility_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONType, nullable=True)
