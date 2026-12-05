from datetime import datetime, timedelta, timezone
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.agents.pharmacy_agent import extract_prescription_ocr_data
from app.core.config import settings
from app.core.permissions import AuthContext, require_permissions, require_pharmacy_context
from app.database.session import get_db
from app.integrations.storage.storage_service import storage_service
from app.models.customer import Customer
from app.models.order import Order
from app.models.prescription import Prescription, PrescriptionItem, PrescriptionReview
from app.schemas.order import PrescriptionOut, PrescriptionReviewRequest
from app.services.audit_service import create_notification, record_audit_log
from app.services.realtime_service import realtime_manager

router = APIRouter(prefix="/prescriptions", tags=["Prescriptions & Pharmacist Review"])


@router.get("", response_model=List[PrescriptionOut])
def list_prescriptions(
    status_filter: Optional[str] = None,
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    query = db.query(Prescription).filter(Prescription.pharmacy_id == ctx.pharmacy_id)
    if status_filter:
        query = query.filter(Prescription.status == status_filter)
    return query.order_by(Prescription.created_at.desc()).all()


@router.post("/upload", response_model=PrescriptionOut, status_code=status.HTTP_201_CREATED)
async def upload_prescription(
    customer_id: UUID = Form(...),
    order_id: Optional[UUID] = Form(default=None),
    doctor_name: Optional[str] = Form(default=None),
    ocr_hint_text: Optional[str] = Form(default=None),
    file: UploadFile = File(...),
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    customer = (
        db.query(Customer)
        .filter(Customer.id == customer_id, Customer.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")

    content = await file.read()
    mime_type = file.content_type or "image/jpeg"
    storage_key = storage_service.save_prescription_file(
        pharmacy_id=str(ctx.pharmacy_id),
        filename=file.filename or "prescription.jpg",
        content=content,
        mime_type=mime_type,
    )

    ocr_data = extract_prescription_ocr_data(
        db,
        pharmacy_id=ctx.pharmacy_id,
        ocr_hint_text=ocr_hint_text,
        file_bytes=content,
        mime_type=mime_type,
    )

    prescription = Prescription(
        pharmacy_id=ctx.pharmacy_id,
        customer_id=customer.id,
        order_id=order_id,
        storage_key=storage_key,
        file_name=file.filename or "prescription.jpg",
        mime_type=mime_type,
        status="Awaiting Pharmacist Review",
        ocr_raw_text=ocr_data["raw_text"],
        ocr_structured_data={"items": [
            {**i, "matched_medicine_id": str(i["matched_medicine_id"]) if i["matched_medicine_id"] else None}
            for i in ocr_data["items"]
        ]},
        doctor_name=doctor_name,
        retention_until=datetime.now(timezone.utc) + timedelta(days=settings.PRESCRIPTION_RETENTION_DAYS),
    )
    db.add(prescription)
    db.flush()

    for item in ocr_data["items"]:
        db.add(
            PrescriptionItem(
                prescription_id=prescription.id,
                extracted_name=item["extracted_name"],
                extracted_strength=item.get("extracted_strength"),
                extracted_dosage=item.get("extracted_dosage"),
                extracted_quantity=item.get("extracted_quantity"),
                matched_medicine_id=item.get("matched_medicine_id"),
                confidence_score=item.get("confidence_score"),
                is_uncertain=item.get("is_uncertain", True),
            )
        )

    if order_id:
        order = db.query(Order).filter(Order.id == order_id, Order.pharmacy_id == ctx.pharmacy_id).first()
        if order:
            order.status = "Under Pharmacist Review"

    create_notification(
        db,
        pharmacy_id=ctx.pharmacy_id,
        category="prescription_review",
        title="Prescription Awaiting Pharmacist Review",
        message=f"Prescription uploaded for {customer.full_name}",
        severity="warning",
        metadata_json={"prescription_id": str(prescription.id)},
    )
    record_audit_log(
        db,
        pharmacy_id=ctx.pharmacy_id,
        actor_user_id=ctx.user.id,
        action="prescription.upload",
        resource_type="prescription",
        resource_id=str(prescription.id),
    )
    db.commit()
    db.refresh(prescription)

    await realtime_manager.broadcast(
        ctx.pharmacy_id,
        "prescription_uploaded",
        {"prescription_id": str(prescription.id), "status": prescription.status},
    )
    return prescription


@router.get("/{prescription_id}", response_model=PrescriptionOut)
def get_prescription(
    prescription_id: UUID,
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    rx = (
        db.query(Prescription)
        .filter(Prescription.id == prescription_id, Prescription.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not rx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prescription not found")
    return rx


@router.get("/{prescription_id}/file")
def download_prescription_file(
    prescription_id: UUID,
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    rx = (
        db.query(Prescription)
        .filter(Prescription.id == prescription_id, Prescription.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not rx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prescription not found")
    data = storage_service.read_prescription_file(rx.storage_key)
    return Response(content=data, media_type=rx.mime_type)


@router.post("/{prescription_id}/review", response_model=PrescriptionOut)
async def review_prescription(
    prescription_id: UUID,
    payload: PrescriptionReviewRequest,
    ctx: AuthContext = Depends(require_permissions("prescription:approve")),
    db: Session = Depends(get_db),
):
    """Strictly requires licensed pharmacist (or super_admin) permission."""
    rx = (
        db.query(Prescription)
        .filter(Prescription.id == prescription_id, Prescription.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not rx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prescription not found")

    prev_status = rx.status
    rx.status = payload.decision
    rx.verified_by_user_id = ctx.user.id
    rx.verified_at = datetime.now(timezone.utc)
    rx.review_notes = payload.notes

    if payload.approved_item_ids is not None:
        approved_set = set(payload.approved_item_ids)
        for item in rx.items:
            item.pharmacist_approved = item.id in approved_set
    elif payload.decision == "Approved":
        for item in rx.items:
            item.pharmacist_approved = True
    elif payload.decision == "Rejected":
        for item in rx.items:
            item.pharmacist_approved = False

    db.add(
        PrescriptionReview(
            pharmacy_id=ctx.pharmacy_id,
            prescription_id=rx.id,
            reviewer_user_id=ctx.user.id,
            previous_status=prev_status,
            new_status=payload.decision,
            decision=payload.decision,
            notes=payload.notes,
        )
    )

    if rx.order_id:
        order = db.query(Order).filter(Order.id == rx.order_id, Order.pharmacy_id == ctx.pharmacy_id).first()
        if order:
            if payload.decision == "Approved":
                order.pharmacist_approved = True
                order.approved_by_user_id = ctx.user.id
                order.status = "Awaiting Customer Confirmation"
            elif payload.decision == "Rejected":
                order.pharmacist_approved = False
                order.status = "Cancelled"

    record_audit_log(
        db,
        pharmacy_id=ctx.pharmacy_id,
        actor_user_id=ctx.user.id,
        action=f"prescription.review.{payload.decision.lower().replace(' ', '_')}",
        resource_type="prescription",
        resource_id=str(rx.id),
        details={"notes": payload.notes},
    )
    db.commit()
    db.refresh(rx)

    await realtime_manager.broadcast(
        ctx.pharmacy_id,
        "prescription_updated",
        {"prescription_id": str(rx.id), "status": rx.status},
    )
    return rx
