from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.customer import Customer, CustomerAddress
from app.models.order import Order, OrderEvent, OrderItem
from app.models.prescription import Prescription
from app.schemas.order import OrderCreate
from app.services.audit_service import create_notification, record_audit_log
from app.services.billing_service import calculate_order_totals, generate_invoice_for_order
from app.services.inventory_service import (
    commit_reserved_stock,
    release_reserved_stock,
    reserve_stock_fefo,
)

VALID_ORDER_STATUSES = {
    "Pending",
    "Awaiting Prescription",
    "Under Pharmacist Review",
    "Awaiting Customer Confirmation",
    "Confirmed",
    "Packing",
    "Ready for Pickup",
    "Out for Delivery",
    "Delivered",
    "Completed",
    "Cancelled",
    "Refunded",
}


def create_order_with_estimate(
    db: Session,
    *,
    pharmacy_id: UUID,
    payload: OrderCreate,
    actor_user_id: Optional[UUID] = None,
) -> Order:
    customer = (
        db.query(Customer)
        .filter(Customer.id == payload.customer_id, Customer.pharmacy_id == pharmacy_id)
        .first()
    )
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found in pharmacy")

    address_snapshot = None
    if payload.delivery_address_id:
        addr = (
            db.query(CustomerAddress)
            .filter(
                CustomerAddress.id == payload.delivery_address_id,
                CustomerAddress.customer_id == customer.id,
                CustomerAddress.pharmacy_id == pharmacy_id,
            )
            .first()
        )
        if not addr:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Delivery address not found")
        address_snapshot = {
            "label": addr.label,
            "address_line1": addr.address_line1,
            "address_line2": addr.address_line2,
            "city": addr.city,
            "state": addr.state,
            "postal_code": addr.postal_code,
        }

    calc_items, totals, requires_rx = calculate_order_totals(
        db,
        pharmacy_id=pharmacy_id,
        items_input=payload.items,
        discount_amount=payload.discount_amount,
        delivery_charge=payload.delivery_charge,
    )

    count = db.query(Order).filter(Order.pharmacy_id == pharmacy_id).count() + 1
    order_number = f"VO-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{count:05d}"

    initial_status = "Awaiting Prescription" if requires_rx else "Awaiting Customer Confirmation"

    order = Order(
        pharmacy_id=pharmacy_id,
        customer_id=customer.id,
        order_number=order_number,
        source=payload.source,
        fulfillment_type=payload.fulfillment_type,
        status=initial_status,
        requires_prescription=requires_rx,
        pharmacist_approved=not requires_rx,
        customer_confirmed=False,
        stock_reserved=False,
        delivery_address_id=payload.delivery_address_id,
        delivery_address_snapshot=address_snapshot,
        subtotal_amount=totals["subtotal_amount"],
        discount_amount=totals["discount_amount"],
        tax_amount=totals["tax_amount"],
        delivery_charge=totals["delivery_charge"],
        total_amount=totals["total_amount"],
        notes=payload.notes,
    )
    db.add(order)
    db.flush()

    for ci in calc_items:
        med = ci["medicine"]
        db.add(
            OrderItem(
                order_id=order.id,
                medicine_id=med.id,
                batch_id=ci["batch_id"],
                medicine_name=med.name,
                quantity=ci["quantity"],
                unit_mrp=ci["unit_mrp"],
                unit_price=ci["unit_price"],
                gst_rate=ci["gst_rate"],
                gst_amount=ci["gst_amount"],
                line_total=ci["line_total"],
                requires_prescription=ci["requires_prescription"],
            )
        )

    db.add(
        OrderEvent(
            pharmacy_id=pharmacy_id,
            order_id=order.id,
            previous_status=None,
            new_status=initial_status,
            actor_user_id=actor_user_id,
            comment="Order created with deterministic bill estimate",
        )
    )
    db.flush()
    generate_invoice_for_order(db, order=order, is_estimate=True)

    create_notification(
        db,
        pharmacy_id=pharmacy_id,
        category="new_order",
        title=f"New Order #{order.order_number}",
        message=f"Order from {customer.full_name} ({initial_status}) - INR {order.total_amount:.2f}",
        severity="info",
        metadata_json={"order_id": str(order.id)},
    )
    record_audit_log(
        db,
        pharmacy_id=pharmacy_id,
        actor_user_id=actor_user_id,
        action="order.create",
        resource_type="order",
        resource_id=str(order.id),
    )
    db.flush()
    return order


def confirm_order_and_reserve_stock(
    db: Session,
    *,
    order: Order,
    actor_user_id: Optional[UUID] = None,
) -> Order:
    if order.requires_prescription and not order.pharmacist_approved:
        approved_rx = (
            db.query(Prescription)
            .filter(
                Prescription.pharmacy_id == order.pharmacy_id,
                Prescription.order_id == order.id,
                Prescription.status == "Approved",
            )
            .first()
        )
        if not approved_rx:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Licensed pharmacist prescription approval is mandatory before confirming this order",
            )
        order.pharmacist_approved = True

    if not order.stock_reserved:
        for item in order.items:
            primary_batch_id, _ = reserve_stock_fefo(
                db,
                pharmacy_id=order.pharmacy_id,
                medicine_id=item.medicine_id,
                quantity=item.quantity,
                reference_type="order",
                reference_id=order.id,
                actor_user_id=actor_user_id,
            )
            item.batch_id = primary_batch_id
        order.stock_reserved = True

    prev = order.status
    order.customer_confirmed = True
    order.status = "Confirmed"
    db.add(
        OrderEvent(
            pharmacy_id=order.pharmacy_id,
            order_id=order.id,
            previous_status=prev,
            new_status="Confirmed",
            actor_user_id=actor_user_id,
            comment="Order confirmed and stock atomically reserved via FEFO",
        )
    )
    generate_invoice_for_order(db, order=order, is_estimate=False)
    db.flush()
    return order


def transition_order_status(
    db: Session,
    *,
    order: Order,
    new_status: str,
    actor_user_id: Optional[UUID] = None,
    comment: Optional[str] = None,
) -> Order:
    if new_status not in VALID_ORDER_STATUSES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid status: {new_status}")

    if new_status == "Confirmed":
        return confirm_order_and_reserve_stock(db, order=order, actor_user_id=actor_user_id)

    prev = order.status

    if new_status in ("Cancelled", "Refunded") and order.stock_reserved:
        for item in order.items:
            release_reserved_stock(
                db,
                pharmacy_id=order.pharmacy_id,
                medicine_id=item.medicine_id,
                quantity=item.quantity,
                batch_id=item.batch_id,
                reference_type="order_cancel",
                reference_id=order.id,
                actor_user_id=actor_user_id,
            )
        order.stock_reserved = False

    if new_status in ("Delivered", "Completed") and order.stock_reserved:
        for item in order.items:
            commit_reserved_stock(
                db,
                pharmacy_id=order.pharmacy_id,
                medicine_id=item.medicine_id,
                quantity=item.quantity,
                batch_id=item.batch_id,
                reference_type="order_complete",
                reference_id=order.id,
                actor_user_id=actor_user_id,
            )
        order.stock_reserved = False

    order.status = new_status
    db.add(
        OrderEvent(
            pharmacy_id=order.pharmacy_id,
            order_id=order.id,
            previous_status=prev,
            new_status=new_status,
            actor_user_id=actor_user_id,
            comment=comment,
        )
    )
    db.flush()
    return order
