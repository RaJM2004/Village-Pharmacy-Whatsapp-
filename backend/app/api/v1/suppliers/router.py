from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.permissions import AuthContext, require_permissions, require_pharmacy_context
from app.database.session import get_db
from app.models.purchasing import Supplier
from app.schemas.inventory import SupplierCreate, SupplierOut, SupplierUpdate

router = APIRouter(prefix="/suppliers", tags=["Suppliers"])


@router.get("", response_model=List[SupplierOut])
def list_suppliers(
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    return (
        db.query(Supplier)
        .filter(Supplier.pharmacy_id == ctx.pharmacy_id, Supplier.is_active.is_(True))
        .order_by(Supplier.name.asc())
        .all()
    )


@router.post("", response_model=SupplierOut, status_code=status.HTTP_201_CREATED)
def create_supplier(
    payload: SupplierCreate,
    ctx: AuthContext = Depends(require_permissions("supplier:manage")),
    db: Session = Depends(get_db),
):
    supplier = Supplier(pharmacy_id=ctx.pharmacy_id, **payload.model_dump())
    db.add(supplier)
    db.commit()
    db.refresh(supplier)
    return supplier


@router.patch("/{supplier_id}", response_model=SupplierOut)
def update_supplier(
    supplier_id: UUID,
    payload: SupplierUpdate,
    ctx: AuthContext = Depends(require_permissions("supplier:manage")),
    db: Session = Depends(get_db),
):
    supplier = (
        db.query(Supplier)
        .filter(Supplier.id == supplier_id, Supplier.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not supplier:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Supplier not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(supplier, field, value)
    db.commit()
    db.refresh(supplier)
    return supplier
