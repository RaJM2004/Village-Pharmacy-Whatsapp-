from datetime import datetime, timezone
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.permissions import AuthContext, require_permissions, require_pharmacy_context
from app.database.session import get_db
from app.models.delivery import DeliveryAssignment, DeliveryPartner
from app.models.order import Order
from app.schemas.operations import (
    DeliveryAssignRequest,
    DeliveryAssignmentOut,
    DeliveryPartnerCreate,
    DeliveryPartnerOut,
    DeliveryStatusUpdate,
)
from app.services.order_service import transition_order_status
from app.services.realtime_service import realtime_manager

router = APIRouter(prefix="/delivery", tags=["Delivery Management"])


@router.get("/partners", response_model=List[DeliveryPartnerOut])
def list_partners(
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    return (
        db.query(DeliveryPartner)
        .filter(DeliveryPartner.pharmacy_id == ctx.pharmacy_id, DeliveryPartner.is_active.is_(True))
        .all()
    )


@router.post("/partners", response_model=DeliveryPartnerOut, status_code=status.HTTP_201_CREATED)
def create_partner(
    payload: DeliveryPartnerCreate,
    ctx: AuthContext = Depends(require_permissions("delivery:manage")),
    db: Session = Depends(get_db),
):
    partner = DeliveryPartner(pharmacy_id=ctx.pharmacy_id, **payload.model_dump())
    db.add(partner)
    db.commit()
    db.refresh(partner)
    return partner


@router.get("/assignments", response_model=List[DeliveryAssignmentOut])
def list_assignments(
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    return (
        db.query(DeliveryAssignment)
        .filter(DeliveryAssignment.pharmacy_id == ctx.pharmacy_id)
        .order_by(DeliveryAssignment.created_at.desc())
        .all()
    )


@router.post("/assign", response_model=DeliveryAssignmentOut, status_code=status.HTTP_201_CREATED)
async def assign_delivery(
    payload: DeliveryAssignRequest,
    ctx: AuthContext = Depends(require_permissions("delivery:manage")),
    db: Session = Depends(get_db),
):
    order = (
        db.query(Order)
        .filter(Order.id == payload.order_id, Order.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    if order.requires_prescription and not order.pharmacist_approved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot dispatch order without pharmacist approval",
        )

    existing = db.query(DeliveryAssignment).filter(DeliveryAssignment.order_id == order.id).first()
    if existing:
        existing.partner_id = payload.partner_id
        existing.delivery_charge = payload.delivery_charge
        existing.delivery_notes = payload.delivery_notes
        assignment = existing
    else:
        assignment = DeliveryAssignment(
            pharmacy_id=ctx.pharmacy_id,
            order_id=order.id,
            partner_id=payload.partner_id,
            delivery_address=order.delivery_address_snapshot or {"address": "Local pickup/delivery"},
            delivery_charge=payload.delivery_charge,
            status="assigned",
            delivery_notes=payload.delivery_notes,
        )
        db.add(assignment)

    db.commit()
    db.refresh(assignment)
    await realtime_manager.broadcast(
        ctx.pharmacy_id,
        "delivery_assigned",
        {"assignment_id": str(assignment.id), "order_id": str(order.id)},
    )
    return assignment


@router.patch("/assignments/{assignment_id}/status", response_model=DeliveryAssignmentOut)
async def update_delivery_status(
    assignment_id: UUID,
    payload: DeliveryStatusUpdate,
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    assignment = (
        db.query(DeliveryAssignment)
        .filter(
            DeliveryAssignment.id == assignment_id,
            DeliveryAssignment.pharmacy_id == ctx.pharmacy_id,
        )
        .first()
    )
    if not assignment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Delivery assignment not found")

    now = datetime.now(timezone.utc)
    assignment.status = payload.status
    if payload.recipient_name:
        assignment.recipient_name = payload.recipient_name
    if payload.proof_of_delivery_url:
        assignment.proof_of_delivery_url = payload.proof_of_delivery_url
    if payload.delivery_notes:
        assignment.delivery_notes = payload.delivery_notes

    order = db.get(Order, assignment.order_id)
    if payload.status == "picked_up":
        assignment.pickup_confirmed_at = now
    elif payload.status in ("dispatched", "out_for_delivery"):
        assignment.dispatched_at = assignment.dispatched_at or now
        if order:
            transition_order_status(
                db, order=order, new_status="Out for Delivery", actor_user_id=ctx.user.id
            )
    elif payload.status == "delivered":
        assignment.delivered_at = now
        if order:
            transition_order_status(
                db, order=order, new_status="Delivered", actor_user_id=ctx.user.id
            )

    db.commit()
    db.refresh(assignment)
    await realtime_manager.broadcast(
        ctx.pharmacy_id,
        "delivery_updated",
        {"assignment_id": str(assignment.id), "status": assignment.status},
    )
    return assignment
