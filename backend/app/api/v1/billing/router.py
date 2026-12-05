from decimal import Decimal
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.permissions import AuthContext, require_pharmacy_context
from app.database.session import get_db
from app.models.billing import Invoice
from app.models.customer import Customer
from app.models.pharmacy import Pharmacy
from app.schemas.operations import InvoiceOut
from app.schemas.order import OrderItemInput
from app.services.billing_service import calculate_order_totals, generate_invoice_pdf_bytes

router = APIRouter(prefix="/billing", tags=["Billing & Invoices"])


class EstimatePreviewRequest(BaseModel):
    items: List[OrderItemInput]
    discount_amount: Decimal = Decimal("0.00")
    delivery_charge: Decimal = Decimal("0.00")


@router.post("/estimate")
def calculate_estimate(
    payload: EstimatePreviewRequest,
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    calc_items, totals, requires_rx = calculate_order_totals(
        db,
        pharmacy_id=ctx.pharmacy_id,
        items_input=payload.items,
        discount_amount=payload.discount_amount,
        delivery_charge=payload.delivery_charge,
    )
    return {
        "requires_prescription": requires_rx,
        "totals": {k: float(v) for k, v in totals.items()},
        "items": [
            {
                "medicine_id": str(ci["medicine"].id),
                "medicine_name": ci["medicine"].name,
                "quantity": ci["quantity"],
                "unit_mrp": float(ci["unit_mrp"]),
                "unit_price": float(ci["unit_price"]),
                "gst_rate": float(ci["gst_rate"]),
                "gst_amount": float(ci["gst_amount"]),
                "line_total": float(ci["line_total"]),
            }
            for ci in calc_items
        ],
    }


@router.get("/invoices", response_model=List[InvoiceOut])
def list_invoices(
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    return (
        db.query(Invoice)
        .filter(Invoice.pharmacy_id == ctx.pharmacy_id)
        .order_by(Invoice.issued_at.desc())
        .all()
    )


@router.get("/invoices/{invoice_id}", response_model=InvoiceOut)
def get_invoice(
    invoice_id: UUID,
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    inv = (
        db.query(Invoice)
        .filter(Invoice.id == invoice_id, Invoice.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not inv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")
    return inv


@router.get("/invoices/{invoice_id}/pdf")
def download_invoice_pdf(
    invoice_id: UUID,
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    inv = (
        db.query(Invoice)
        .filter(Invoice.id == invoice_id, Invoice.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not inv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")
    pharmacy = db.get(Pharmacy, inv.pharmacy_id)
    customer = db.get(Customer, inv.customer_id)
    pdf_bytes = generate_invoice_pdf_bytes(inv, pharmacy, customer)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{inv.invoice_number}.pdf"'},
    )
