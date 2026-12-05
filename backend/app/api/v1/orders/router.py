from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.permissions import AuthContext, require_permissions, require_pharmacy_context
from app.database.session import get_db
from app.models.order import Order
from app.schemas.order import OrderCreate, OrderOut, OrderStatusUpdate
from app.services.order_service import (
    confirm_order_and_reserve_stock,
    create_order_with_estimate,
    transition_order_status,
)
from app.services.realtime_service import realtime_manager

router = APIRouter(prefix="/orders", tags=["Orders"])


@router.get("", response_model=List[OrderOut])
def list_orders(
    status_filter: Optional[str] = None,
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    query = db.query(Order).filter(Order.pharmacy_id == ctx.pharmacy_id)
    if status_filter:
        query = query.filter(Order.status == status_filter)
    return query.order_by(Order.created_at.desc()).all()


@router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
async def create_order(
    payload: OrderCreate,
    ctx: AuthContext = Depends(require_permissions("order:write")),
    db: Session = Depends(get_db),
):
    order = create_order_with_estimate(
        db,
        pharmacy_id=ctx.pharmacy_id,
        payload=payload,
        actor_user_id=ctx.user.id,
    )
    db.commit()
    db.refresh(order)

    await realtime_manager.broadcast(
        ctx.pharmacy_id,
        "new_order",
        {"order_id": str(order.id), "order_number": order.order_number, "status": order.status},
    )
    return order


@router.get("/{order_id}", response_model=OrderOut)
def get_order(
    order_id: UUID,
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    order = db.query(Order).filter(Order.id == order_id, Order.pharmacy_id == ctx.pharmacy_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return order


@router.post("/{order_id}/confirm", response_model=OrderOut)
async def confirm_order(
    order_id: UUID,
    ctx: AuthContext = Depends(require_permissions("order:write")),
    db: Session = Depends(get_db),
):
    order = db.query(Order).filter(Order.id == order_id, Order.pharmacy_id == ctx.pharmacy_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    order = confirm_order_and_reserve_stock(db, order=order, actor_user_id=ctx.user.id)
    db.commit()
    db.refresh(order)

    await realtime_manager.broadcast(
        ctx.pharmacy_id,
        "order_confirmed",
        {"order_id": str(order.id), "order_number": order.order_number, "status": order.status},
    )
    return order


@router.patch("/{order_id}/status", response_model=OrderOut)
async def update_order_status(
    order_id: UUID,
    payload: OrderStatusUpdate,
    ctx: AuthContext = Depends(require_permissions("order:write")),
    db: Session = Depends(get_db),
):
    order = db.query(Order).filter(Order.id == order_id, Order.pharmacy_id == ctx.pharmacy_id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    order = transition_order_status(
        db,
        order=order,
        new_status=payload.status,
        actor_user_id=ctx.user.id,
        comment=payload.comment,
    )
    db.commit()
    db.refresh(order)

    await realtime_manager.broadcast(
        ctx.pharmacy_id,
        "order_updated",
        {"order_id": str(order.id), "order_number": order.order_number, "status": order.status},
    )
    return order
