from datetime import date, timedelta
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.permissions import AuthContext, require_permissions, require_pharmacy_context
from app.database.session import get_db
from app.models.medicine import Medicine, MedicineBatch
from app.schemas.inventory import BatchCreate, BatchOut
from app.services.inventory_service import add_batch_stock

router = APIRouter(prefix="/batches", tags=["Batch & Expiry Management"])


def _to_batch_out(db: Session, batch: MedicineBatch) -> BatchOut:
    med = db.get(Medicine, batch.medicine_id)
    return BatchOut(
        id=batch.id,
        pharmacy_id=batch.pharmacy_id,
        medicine_id=batch.medicine_id,
        supplier_id=batch.supplier_id,
        batch_number=batch.batch_number,
        manufacturing_date=batch.manufacturing_date,
        expiry_date=batch.expiry_date,
        purchase_quantity=batch.purchase_quantity,
        available_quantity=batch.available_quantity,
        reserved_quantity=batch.reserved_quantity,
        purchase_price=batch.purchase_price,
        mrp=batch.mrp,
        selling_price=batch.selling_price,
        is_active=batch.is_active,
        medicine_name=med.name if med else None,
    )


@router.get("", response_model=List[BatchOut])
def list_batches(
    medicine_id: Optional[UUID] = None,
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    query = db.query(MedicineBatch).filter(MedicineBatch.pharmacy_id == ctx.pharmacy_id)
    if medicine_id:
        query = query.filter(MedicineBatch.medicine_id == medicine_id)
    rows = query.order_by(MedicineBatch.expiry_date.asc()).all()
    return [_to_batch_out(db, b) for b in rows]


@router.post("", response_model=BatchOut, status_code=status.HTTP_201_CREATED)
def create_or_add_batch(
    payload: BatchCreate,
    ctx: AuthContext = Depends(require_permissions("inventory:write")),
    db: Session = Depends(get_db),
):
    batch = add_batch_stock(
        db,
        pharmacy_id=ctx.pharmacy_id,
        medicine_id=payload.medicine_id,
        supplier_id=payload.supplier_id,
        batch_number=payload.batch_number,
        manufacturing_date=payload.manufacturing_date,
        expiry_date=payload.expiry_date,
        purchase_quantity=payload.purchase_quantity,
        purchase_price=payload.purchase_price,
        mrp=payload.mrp,
        selling_price=payload.selling_price,
        actor_user_id=ctx.user.id,
    )
    db.commit()
    db.refresh(batch)
    return _to_batch_out(db, batch)


@router.get("/expiring", response_model=List[BatchOut])
def expiring_batches(
    within_days: int = 60,
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    today = date.today()
    cutoff = today + timedelta(days=within_days)
    rows = (
        db.query(MedicineBatch)
        .filter(
            MedicineBatch.pharmacy_id == ctx.pharmacy_id,
            MedicineBatch.expiry_date >= today,
            MedicineBatch.expiry_date <= cutoff,
            MedicineBatch.available_quantity > 0,
        )
        .order_by(MedicineBatch.expiry_date.asc())
        .all()
    )
    return [_to_batch_out(db, b) for b in rows]


@router.get("/expired", response_model=List[BatchOut])
def expired_batches(
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    today = date.today()
    rows = (
        db.query(MedicineBatch)
        .filter(
            MedicineBatch.pharmacy_id == ctx.pharmacy_id,
            MedicineBatch.expiry_date < today,
            MedicineBatch.available_quantity > 0,
        )
        .order_by(MedicineBatch.expiry_date.asc())
        .all()
    )
    return [_to_batch_out(db, b) for b in rows]
