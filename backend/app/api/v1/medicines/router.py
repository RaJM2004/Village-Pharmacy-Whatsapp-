from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.permissions import AuthContext, require_permissions, require_pharmacy_context
from app.database.session import get_db
from app.models.inventory import Inventory
from app.models.medicine import Medicine, MedicineCategory
from app.schemas.inventory import (
    CategoryCreate,
    CategoryOut,
    MedicineCreate,
    MedicineOut,
    MedicineUpdate,
)

router = APIRouter(prefix="/medicines", tags=["Medicine Catalogue"])


def _enrich_medicine(db: Session, med: Medicine) -> MedicineOut:
    inv = (
        db.query(Inventory)
        .filter(Inventory.pharmacy_id == med.pharmacy_id, Inventory.medicine_id == med.id)
        .first()
    )
    return MedicineOut(
        id=med.id,
        pharmacy_id=med.pharmacy_id,
        category_id=med.category_id,
        name=med.name,
        generic_name=med.generic_name,
        brand_name=med.brand_name,
        composition=med.composition,
        strength=med.strength,
        dosage_form=med.dosage_form,
        manufacturer=med.manufacturer,
        sku=med.sku,
        barcode=med.barcode,
        hsn_code=med.hsn_code,
        gst_rate=med.gst_rate,
        prescription_required=med.prescription_required,
        schedule_classification=med.schedule_classification,
        mrp=med.mrp,
        purchase_price=med.purchase_price,
        selling_price=med.selling_price,
        min_stock_level=med.min_stock_level,
        image_url=med.image_url,
        description=med.description,
        is_active=med.is_active,
        total_available=inv.total_available if inv else 0,
        total_reserved=inv.total_reserved if inv else 0,
        created_at=med.created_at,
    )


@router.get("/categories", response_model=List[CategoryOut])
def list_categories(
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    return (
        db.query(MedicineCategory)
        .filter(or_(MedicineCategory.pharmacy_id == ctx.pharmacy_id, MedicineCategory.pharmacy_id.is_(None)))
        .order_by(MedicineCategory.name.asc())
        .all()
    )


@router.post("/categories", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
def create_category(
    payload: CategoryCreate,
    ctx: AuthContext = Depends(require_permissions("medicine:write")),
    db: Session = Depends(get_db),
):
    cat = MedicineCategory(
        pharmacy_id=ctx.pharmacy_id,
        name=payload.name,
        description=payload.description,
    )
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return cat


@router.get("", response_model=List[MedicineOut])
def list_medicines(
    q: Optional[str] = Query(default=None, description="Search name, generic, brand, composition, barcode, SKU"),
    category_id: Optional[UUID] = None,
    manufacturer: Optional[str] = None,
    dosage_form: Optional[str] = None,
    strength: Optional[str] = None,
    prescription_required: Optional[bool] = None,
    include_inactive: bool = False,
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    query = db.query(Medicine).filter(Medicine.pharmacy_id == ctx.pharmacy_id)
    if not include_inactive:
        query = query.filter(Medicine.is_active.is_(True))
    if q:
        pat = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Medicine.name.ilike(pat),
                Medicine.generic_name.ilike(pat),
                Medicine.brand_name.ilike(pat),
                Medicine.composition.ilike(pat),
                Medicine.sku.ilike(pat),
                Medicine.barcode.ilike(pat),
            )
        )
    if category_id:
        query = query.filter(Medicine.category_id == category_id)
    if manufacturer:
        query = query.filter(Medicine.manufacturer.ilike(f"%{manufacturer}%"))
    if dosage_form:
        query = query.filter(Medicine.dosage_form.ilike(f"%{dosage_form}%"))
    if strength:
        query = query.filter(Medicine.strength.ilike(f"%{strength}%"))
    if prescription_required is not None:
        query = query.filter(Medicine.prescription_required.is_(prescription_required))

    rows = query.order_by(Medicine.name.asc()).all()
    return [_enrich_medicine(db, m) for m in rows]


@router.post("", response_model=MedicineOut, status_code=status.HTTP_201_CREATED)
def create_medicine(
    payload: MedicineCreate,
    ctx: AuthContext = Depends(require_permissions("medicine:write")),
    db: Session = Depends(get_db),
):
    if not ctx.pharmacy_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Pharmacy context required")

    dup = (
        db.query(Medicine)
        .filter(Medicine.pharmacy_id == ctx.pharmacy_id, Medicine.sku == payload.sku)
        .first()
    )
    if dup:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="SKU already exists in pharmacy")

    med = Medicine(pharmacy_id=ctx.pharmacy_id, **payload.model_dump())
    db.add(med)
    db.flush()
    db.add(Inventory(pharmacy_id=ctx.pharmacy_id, medicine_id=med.id))
    db.commit()
    db.refresh(med)
    return _enrich_medicine(db, med)


@router.get("/{medicine_id}", response_model=MedicineOut)
def get_medicine(
    medicine_id: UUID,
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    med = (
        db.query(Medicine)
        .filter(Medicine.id == medicine_id, Medicine.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not med:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medicine not found")
    return _enrich_medicine(db, med)


@router.patch("/{medicine_id}", response_model=MedicineOut)
def update_medicine(
    medicine_id: UUID,
    payload: MedicineUpdate,
    ctx: AuthContext = Depends(require_permissions("medicine:write")),
    db: Session = Depends(get_db),
):
    med = (
        db.query(Medicine)
        .filter(Medicine.id == medicine_id, Medicine.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not med:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medicine not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(med, field, value)
    db.commit()
    db.refresh(med)
    return _enrich_medicine(db, med)


@router.delete("/{medicine_id}", status_code=status.HTTP_200_OK)
def deactivate_medicine(
    medicine_id: UUID,
    ctx: AuthContext = Depends(require_permissions("medicine:write")),
    db: Session = Depends(get_db),
):
    med = (
        db.query(Medicine)
        .filter(Medicine.id == medicine_id, Medicine.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not med:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medicine not found")
    inv = (
        db.query(Inventory)
        .filter(Inventory.pharmacy_id == ctx.pharmacy_id, Inventory.medicine_id == med.id)
        .first()
    )
    if inv and inv.total_reserved > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot deactivate medicine with active reserved order quantities",
        )
    med.is_active = False
    db.commit()
    return {"status": "deactivated", "id": str(med.id)}
