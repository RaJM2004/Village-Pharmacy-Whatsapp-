from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO
from typing import Dict, List, Optional, Tuple
from uuid import UUID

from fastapi import HTTPException, status
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from sqlalchemy.orm import Session

from app.models.billing import Invoice, InvoiceItem
from app.models.customer import Customer
from app.models.medicine import Medicine, MedicineBatch
from app.models.order import Order
from app.models.pharmacy import Pharmacy
from app.schemas.order import OrderItemInput


def _q(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate_order_totals(
    db: Session,
    *,
    pharmacy_id: UUID,
    items_input: List[OrderItemInput],
    discount_amount: Decimal = Decimal("0.00"),
    delivery_charge: Decimal = Decimal("0.00"),
) -> Tuple[List[Dict], Dict[str, Decimal], bool]:
    """Deterministic pricing & GST calculation strictly from verified catalogue records."""
    calculated_items: List[Dict] = []
    subtotal = Decimal("0.00")
    total_tax = Decimal("0.00")
    requires_prescription = False
    today = date.today()

    for item_in in items_input:
        medicine = (
            db.query(Medicine)
            .filter(
                Medicine.id == item_in.medicine_id,
                Medicine.pharmacy_id == pharmacy_id,
                Medicine.is_active.is_(True),
            )
            .first()
        )
        if not medicine:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Medicine {item_in.medicine_id} not found or inactive in pharmacy",
            )

        if medicine.prescription_required or medicine.schedule_classification in ("H", "H1", "X"):
            requires_prescription = True

        fefo_batch = (
            db.query(MedicineBatch)
            .filter(
                MedicineBatch.pharmacy_id == pharmacy_id,
                MedicineBatch.medicine_id == medicine.id,
                MedicineBatch.is_active.is_(True),
                MedicineBatch.expiry_date >= today,
                MedicineBatch.available_quantity > 0,
            )
            .order_by(MedicineBatch.expiry_date.asc())
            .first()
        )

        unit_price = fefo_batch.selling_price if fefo_batch else medicine.selling_price
        unit_mrp = fefo_batch.mrp if fefo_batch else medicine.mrp
        qty = Decimal(item_in.quantity)
        base_line = _q(unit_price * qty)
        gst_amount = _q(base_line * medicine.gst_rate / Decimal("100"))
        line_total = _q(base_line + gst_amount)

        subtotal += base_line
        total_tax += gst_amount

        calculated_items.append(
            {
                "medicine": medicine,
                "batch_id": fefo_batch.id if fefo_batch else None,
                "batch_number": fefo_batch.batch_number if fefo_batch else None,
                "quantity": item_in.quantity,
                "unit_mrp": _q(unit_mrp),
                "unit_price": _q(unit_price),
                "gst_rate": medicine.gst_rate,
                "gst_amount": gst_amount,
                "line_total": line_total,
                "requires_prescription": medicine.prescription_required
                or medicine.schedule_classification in ("H", "H1", "X"),
            }
        )

    capped_discount = min(discount_amount, subtotal)
    grand_total = _q(subtotal - capped_discount + total_tax + delivery_charge)
    totals = {
        "subtotal_amount": _q(subtotal),
        "discount_amount": _q(capped_discount),
        "tax_amount": _q(total_tax),
        "delivery_charge": _q(delivery_charge),
        "total_amount": max(Decimal("0.00"), grand_total),
    }
    return calculated_items, totals, requires_prescription


def generate_invoice_for_order(
    db: Session,
    *,
    order: Order,
    is_estimate: bool = False,
) -> Invoice:
    existing = (
        db.query(Invoice)
        .filter(Invoice.order_id == order.id, Invoice.is_estimate.is_(is_estimate))
        .first()
    )
    if existing:
        return existing

    prefix = "EST" if is_estimate else "INV"
    count = db.query(Invoice).filter(Invoice.pharmacy_id == order.pharmacy_id).count() + 1
    invoice_number = f"{prefix}-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{count:05d}"

    invoice = Invoice(
        pharmacy_id=order.pharmacy_id,
        order_id=order.id,
        customer_id=order.customer_id,
        invoice_number=invoice_number,
        is_estimate=is_estimate,
        subtotal_amount=order.subtotal_amount,
        discount_amount=order.discount_amount,
        gst_amount=order.tax_amount,
        delivery_charge=order.delivery_charge,
        total_amount=order.total_amount,
        payment_status="unpaid",
        issued_at=datetime.now(timezone.utc),
    )
    db.add(invoice)
    db.flush()

    for oi in order.items:
        med = db.get(Medicine, oi.medicine_id)
        batch = db.get(MedicineBatch, oi.batch_id) if oi.batch_id else None
        db.add(
            InvoiceItem(
                invoice_id=invoice.id,
                medicine_id=oi.medicine_id,
                batch_number=batch.batch_number if batch else None,
                medicine_name=oi.medicine_name,
                hsn_code=med.hsn_code if med else None,
                quantity=oi.quantity,
                mrp=oi.unit_mrp,
                selling_price=oi.unit_price,
                gst_rate=oi.gst_rate,
                gst_amount=oi.gst_amount,
                line_total=oi.line_total,
            )
        )
    db.flush()
    return invoice


def generate_invoice_pdf_bytes(
    invoice: Invoice,
    pharmacy: Optional[Pharmacy],
    customer: Optional[Customer],
) -> bytes:
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    y = height - 50

    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(45, y, pharmacy.name if pharmacy else "Village One Pharmacy")
    y -= 18
    pdf.setFont("Helvetica", 9)
    if pharmacy:
        pdf.drawString(45, y, f"{pharmacy.address_line1}, {pharmacy.city}, {pharmacy.state} - {pharmacy.postal_code}")
        y -= 14
        pdf.drawString(45, y, f"Phone: {pharmacy.phone} | Drug License: {pharmacy.drug_license_number}")
        if pharmacy.gstin:
            y -= 14
            pdf.drawString(45, y, f"GSTIN: {pharmacy.gstin}")

    y -= 26
    pdf.setFont("Helvetica-Bold", 12)
    doc_title = "ESTIMATED PHARMACY BILL" if invoice.is_estimate else "TAX INVOICE"
    pdf.drawString(45, y, f"{doc_title} #{invoice.invoice_number}")
    pdf.setFont("Helvetica", 9)
    pdf.drawRightString(width - 45, y, f"Date: {invoice.issued_at.strftime('%Y-%m-%d %H:%M UTC')}")

    y -= 18
    if customer:
        pdf.drawString(45, y, f"Patient / Customer: {customer.full_name} ({customer.phone})")

    y -= 24
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawString(45, y, "Medicine")
    pdf.drawString(245, y, "Batch")
    pdf.drawString(315, y, "Qty")
    pdf.drawString(360, y, "Price")
    pdf.drawString(425, y, "GST")
    pdf.drawRightString(width - 45, y, "Total (INR)")
    y -= 6
    pdf.line(45, y, width - 45, y)
    y -= 16

    pdf.setFont("Helvetica", 9)
    for item in invoice.items:
        if y < 100:
            pdf.showPage()
            y = height - 50
        pdf.drawString(45, y, item.medicine_name[:34])
        pdf.drawString(245, y, (item.batch_number or "-")[:12])
        pdf.drawString(315, y, str(item.quantity))
        pdf.drawString(360, y, f"{item.selling_price:.2f}")
        pdf.drawString(425, y, f"{item.gst_amount:.2f}")
        pdf.drawRightString(width - 45, y, f"{item.line_total:.2f}")
        y -= 16

    y -= 10
    pdf.line(300, y, width - 45, y)
    y -= 16
    pdf.drawString(320, y, "Subtotal:")
    pdf.drawRightString(width - 45, y, f"INR {invoice.subtotal_amount:.2f}")
    y -= 14
    pdf.drawString(320, y, "Discount:")
    pdf.drawRightString(width - 45, y, f"- INR {invoice.discount_amount:.2f}")
    y -= 14
    pdf.drawString(320, y, "GST:")
    pdf.drawRightString(width - 45, y, f"INR {invoice.gst_amount:.2f}")
    y -= 14
    pdf.drawString(320, y, "Delivery:")
    pdf.drawRightString(width - 45, y, f"INR {invoice.delivery_charge:.2f}")
    y -= 18
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(320, y, "Grand Total:")
    pdf.drawRightString(width - 45, y, f"INR {invoice.total_amount:.2f}")

    pdf.showPage()
    pdf.save()
    return buffer.getvalue()
