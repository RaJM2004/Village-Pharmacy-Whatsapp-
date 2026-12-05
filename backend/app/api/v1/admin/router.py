from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.permissions import ROLE_SUPER_ADMIN, AuthContext, require_pharmacy_context, require_roles
from app.database.session import get_db
from app.models.admin import AuditLog, Notification, Subscription
from app.models.pharmacy import Pharmacy
from app.schemas.auth import PharmacyOut

router = APIRouter(prefix="/admin", tags=["Administration & Compliance"])


@router.get("/notifications")
def list_notifications(
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    return (
        db.query(Notification)
        .filter(Notification.pharmacy_id == ctx.pharmacy_id)
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: UUID,
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    notif = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not notif:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    notif.is_read = True
    db.commit()
    return {"status": "read"}


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = 100,
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    return (
        db.query(AuditLog)
        .filter(AuditLog.pharmacy_id == ctx.pharmacy_id)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
        .all()
    )


@router.get("/subscription")
def get_subscription(
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    sub = db.query(Subscription).filter(Subscription.pharmacy_id == ctx.pharmacy_id).first()
    if not sub:
        sub = Subscription(pharmacy_id=ctx.pharmacy_id, plan_name="growth", status="active")
        db.add(sub)
        db.commit()
        db.refresh(sub)
    return sub


@router.get("/pharmacies", response_model=List[PharmacyOut])
def list_all_pharmacies(
    _: AuthContext = Depends(require_roles(ROLE_SUPER_ADMIN)),
    db: Session = Depends(get_db),
):
    return db.query(Pharmacy).order_by(Pharmacy.created_at.desc()).all()
