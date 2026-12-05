from typing import Any, Dict, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.admin import AuditLog, Notification


def record_audit_log(
    db: Session,
    *,
    pharmacy_id: Optional[UUID],
    actor_user_id: Optional[UUID],
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    entry = AuditLog(
        pharmacy_id=pharmacy_id,
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details,
        ip_address=ip_address,
    )
    db.add(entry)
    return entry


def create_notification(
    db: Session,
    *,
    pharmacy_id: UUID,
    category: str,
    title: str,
    message: str,
    severity: str = "info",
    recipient_user_id: Optional[UUID] = None,
    metadata_json: Optional[Dict[str, Any]] = None,
) -> Notification:
    notif = Notification(
        pharmacy_id=pharmacy_id,
        recipient_user_id=recipient_user_id,
        category=category,
        title=title,
        message=message,
        severity=severity,
        metadata_json=metadata_json,
    )
    db.add(notif)
    return notif
