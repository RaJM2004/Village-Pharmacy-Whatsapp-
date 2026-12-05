from datetime import datetime, timezone
from decimal import Decimal
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.permissions import AuthContext, require_permissions, require_pharmacy_context
from app.database.session import get_db
from app.models.booking import Booking, BookingItem, BookingSlot
from app.models.customer import Customer
from app.models.medicine import Medicine
from app.schemas.operations import (
    BookingCreate,
    BookingOut,
    BookingSlotCreate,
    BookingSlotOut,
)
from app.schemas.order import OrderCreate, OrderItemInput, OrderOut
from app.services.audit_service import create_notification
from app.services.order_service import create_order_with_estimate
from app.services.realtime_service import realtime_manager

router = APIRouter(prefix="/bookings", tags=["Bookings & Scheduling"])


@router.get("/slots", response_model=List[BookingSlotOut])
def list_slots(
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    return (
        db.query(BookingSlot)
        .filter(BookingSlot.pharmacy_id == ctx.pharmacy_id, BookingSlot.is_active.is_(True))
        .order_by(BookingSlot.slot_date.asc(), BookingSlot.start_time.asc())
        .all()
    )


@router.post("/slots", response_model=BookingSlotOut, status_code=status.HTTP_201_CREATED)
def create_slot(
    payload: BookingSlotCreate,
    ctx: AuthContext = Depends(require_permissions("booking:manage")),
    db: Session = Depends(get_db),
):
    dup = (
        db.query(BookingSlot)
        .filter(
            BookingSlot.pharmacy_id == ctx.pharmacy_id,
            BookingSlot.slot_date == payload.slot_date,
            BookingSlot.start_time == payload.start_time,
            BookingSlot.slot_type == payload.slot_type,
        )
        .first()
    )
    if dup:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Slot already exists")
    slot = BookingSlot(pharmacy_id=ctx.pharmacy_id, **payload.model_dump())
    db.add(slot)
    db.commit()
    db.refresh(slot)
    return slot


@router.get("", response_model=List[BookingOut])
def list_bookings(
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    return (
        db.query(Booking)
        .filter(Booking.pharmacy_id == ctx.pharmacy_id)
        .order_by(Booking.scheduled_date.asc(), Booking.created_at.desc())
        .all()
    )


@router.post("", response_model=BookingOut, status_code=status.HTTP_201_CREATED)
async def create_booking(
    payload: BookingCreate,
    ctx: AuthContext = Depends(require_permissions("booking:manage")),
    db: Session = Depends(get_db),
):
    customer = (
        db.query(Customer)
        .filter(Customer.id == payload.customer_id, Customer.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")

    if payload.is_repeat_refill and not customer.refill_reminder_consent:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Customer consent is required for repeat refill reminders",
        )

    dup_booking = (
        db.query(Booking)
        .filter(
            Booking.pharmacy_id == ctx.pharmacy_id,
            Booking.customer_id == customer.id,
            Booking.scheduled_date == payload.scheduled_date,
            Booking.time_slot_label == payload.time_slot_label,
            Booking.status != "cancelled",
        )
        .first()
    )
    if dup_booking:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate booking for same customer and time slot",
        )

    if payload.slot_id:
        slot = (
            db.query(BookingSlot)
            .filter(BookingSlot.id == payload.slot_id, BookingSlot.pharmacy_id == ctx.pharmacy_id)
            .with_for_update()
            .first()
        )
        if not slot or not slot.is_active:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking slot not found")
        if slot.booked_count >= slot.max_capacity:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Selected delivery/pickup slot is at full capacity",
            )
        slot.booked_count += 1

    est_amount = Decimal("0.00")
    req_rx = False
    for item in payload.items:
        if item.medicine_id:
            med = db.get(Medicine, item.medicine_id)
            if med and med.pharmacy_id == ctx.pharmacy_id:
                est_amount += med.selling_price * Decimal(item.quantity)
                if med.prescription_required or med.schedule_classification in ("H", "H1", "X"):
                    req_rx = True

    count = db.query(Booking).filter(Booking.pharmacy_id == ctx.pharmacy_id).count() + 1
    booking_code = f"BK-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{count:04d}"

    booking = Booking(
        pharmacy_id=ctx.pharmacy_id,
        customer_id=customer.id,
        slot_id=payload.slot_id,
        booking_code=booking_code,
        booking_type=payload.booking_type,
        scheduled_date=payload.scheduled_date,
        time_slot_label=payload.time_slot_label,
        delivery_address=payload.delivery_address,
        status="scheduled",
        estimated_amount=est_amount.quantize(Decimal("0.01")),
        is_repeat_refill=payload.is_repeat_refill,
        refill_interval_days=payload.refill_interval_days,
        requires_pharmacist_review=req_rx,
        notes=payload.notes,
    )
    db.add(booking)
    db.flush()

    for item in payload.items:
        db.add(
            BookingItem(
                booking_id=booking.id,
                medicine_id=item.medicine_id,
                medicine_name=item.medicine_name,
                quantity=item.quantity,
            )
        )

    create_notification(
        db,
        pharmacy_id=ctx.pharmacy_id,
        category="new_booking",
        title=f"New Booking {booking.booking_code}",
        message=f"Scheduled {booking.booking_type} for {customer.full_name} on {booking.scheduled_date}",
        severity="info",
    )
    db.commit()
    db.refresh(booking)

    await realtime_manager.broadcast(
        ctx.pharmacy_id,
        "booking_confirmed",
        {"booking_id": str(booking.id), "booking_code": booking.booking_code},
    )
    return booking


@router.post("/{booking_id}/convert-to-order", response_model=OrderOut)
def convert_booking_to_order(
    booking_id: UUID,
    ctx: AuthContext = Depends(require_permissions("order:write")),
    db: Session = Depends(get_db),
):
    """Scheduled bookings still undergo stock checks and pharmacist verification if Rx."""
    booking = (
        db.query(Booking)
        .filter(Booking.id == booking_id, Booking.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not booking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")
    if booking.order_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Booking already converted to order")

    order_items = [
        OrderItemInput(medicine_id=item.medicine_id, quantity=item.quantity)
        for item in booking.items
        if item.medicine_id is not None
    ]
    if not order_items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Booking items must be linked to catalogue medicines before converting to order",
        )

    fulfillment = "pickup" if "pickup" in booking.booking_type else "delivery"
    order = create_order_with_estimate(
        db,
        pharmacy_id=ctx.pharmacy_id,
        payload=OrderCreate(
            customer_id=booking.customer_id,
            source="booking",
            fulfillment_type=fulfillment,
            notes=f"From booking {booking.booking_code}",
            items=order_items,
        ),
        actor_user_id=ctx.user.id,
    )
    booking.order_id = order.id
    booking.status = "converted"
    db.commit()
    db.refresh(order)
    return order
