from datetime import date, datetime, timezone
from decimal import Decimal
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.permissions import AuthContext, require_permissions, require_pharmacy_context
from app.database.session import get_db
from app.models.purchasing import PurchaseOrder, PurchaseOrderItem, Supplier
from app.schemas.inventory import PurchaseOrderCreate, PurchaseOrderOut, PurchasePaymentRequest
from app.services.inventory_service import add_batch_stock

router = APIRouter(prefix="/purchases", tags=["Purchases & Stock Receiving"])


@router.get("", response_model=List[PurchaseOrderOut])
def list_purchases(
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    return (
        db.query(PurchaseOrder)
        .filter(PurchaseOrder.pharmacy_id == ctx.pharmacy_id)
        .order_by(PurchaseOrder.created_at.desc())
        .all()
    )


@router.post("", response_model=PurchaseOrderOut, status_code=status.HTTP_201_CREATED)
def create_purchase_order(
    payload: PurchaseOrderCreate,
    ctx: AuthContext = Depends(require_permissions("purchase:manage")),
    db: Session = Depends(get_db),
):
    supplier = (
        db.query(Supplier)
        .filter(Supplier.id == payload.supplier_id, Supplier.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not supplier:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Supplier not found")

    count = db.query(PurchaseOrder).filter(PurchaseOrder.pharmacy_id == ctx.pharmacy_id).count() + 1
    po_number = f"PO-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{count:04d}"

    total = Decimal("0.00")
    po = PurchaseOrder(
        pharmacy_id=ctx.pharmacy_id,
        supplier_id=supplier.id,
        po_number=po_number,
        invoice_number=payload.invoice_number,
        status="ordered",
        order_date=payload.order_date,
        notes=payload.notes,
        created_by_user_id=ctx.user.id,
    )
    db.add(po)
    db.flush()

    for item in payload.items:
        line_total = (Decimal(item.quantity) * item.purchase_price).quantize(Decimal("0.01"))
        total += line_total
        db.add(
            PurchaseOrderItem(
                purchase_order_id=po.id,
                medicine_id=item.medicine_id,
                batch_number=item.batch_number,
                manufacturing_date=item.manufacturing_date,
                expiry_date=item.expiry_date,
                quantity=item.quantity,
                purchase_price=item.purchase_price,
                mrp=item.mrp,
                selling_price=item.selling_price,
                line_total=line_total,
            )
        )

    po.total_amount = total
    db.commit()
    db.refresh(po)
    return po


@router.post("/{purchase_id}/receive", response_model=PurchaseOrderOut)
def receive_purchase_stock(
    purchase_id: UUID,
    ctx: AuthContext = Depends(require_permissions("purchase:manage")),
    db: Session = Depends(get_db),
):
    po = (
        db.query(PurchaseOrder)
        .filter(PurchaseOrder.id == purchase_id, PurchaseOrder.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not po:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Purchase order not found")
    if po.status == "received":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Purchase order already received")

    for item in po.items:
        qty_to_receive = item.quantity - item.received_quantity
        if qty_to_receive > 0:
            add_batch_stock(
                db,
                pharmacy_id=ctx.pharmacy_id,
                medicine_id=item.medicine_id,
                supplier_id=po.supplier_id,
                batch_number=item.batch_number,
                manufacturing_date=item.manufacturing_date,
                expiry_date=item.expiry_date,
                purchase_quantity=qty_to_receive,
                purchase_price=item.purchase_price,
                mrp=item.mrp,
                selling_price=item.selling_price,
                actor_user_id=ctx.user.id,
                reference_type="purchase_order",
                reference_id=po.id,
                notes=f"Received via PO {po.po_number}",
            )
            item.received_quantity = item.quantity

    po.status = "received"
    po.received_date = date.today()
    supplier = db.get(Supplier, po.supplier_id)
    if supplier:
        supplier.outstanding_balance += po.total_amount - po.paid_amount
    db.commit()
    db.refresh(po)
    return po


@router.post("/{purchase_id}/pay", response_model=PurchaseOrderOut)
def record_supplier_payment(
    purchase_id: UUID,
    payload: PurchasePaymentRequest,
    ctx: AuthContext = Depends(require_permissions("purchase:manage")),
    db: Session = Depends(get_db),
):
    po = (
        db.query(PurchaseOrder)
        .filter(PurchaseOrder.id == purchase_id, PurchaseOrder.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not po:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Purchase order not found")

    po.paid_amount += payload.amount
    if po.paid_amount >= po.total_amount:
        po.payment_status = "paid"
    else:
        po.payment_status = "partial"

    supplier = db.get(Supplier, po.supplier_id)
    if supplier:
        supplier.outstanding_balance = max(Decimal("0.00"), supplier.outstanding_balance - payload.amount)

    db.commit()
    db.refresh(po)
    return po
