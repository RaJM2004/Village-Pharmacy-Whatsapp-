from decimal import Decimal
from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.permissions import AuthContext, require_permissions, require_pharmacy_context
from app.database.session import get_db
from app.models.inventory import Inventory, InventoryTransaction
from app.models.medicine import Medicine
from app.schemas.inventory import (
    InventorySummaryOut,
    InventoryTransactionOut,
    StockAdjustmentRequest,
)
from app.services.inventory_service import adjust_stock

router = APIRouter(prefix="/inventory", tags=["Inventory"])


@router.get("", response_model=List[InventorySummaryOut])
def list_inventory(
    low_stock_only: bool = False,
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    rows = db.query(Inventory).filter(Inventory.pharmacy_id == ctx.pharmacy_id).all()
    results: List[InventorySummaryOut] = []
    for inv in rows:
        med = db.get(Medicine, inv.medicine_id)
        min_level = med.min_stock_level if med else 10
        is_low = inv.total_available <= min_level
        if low_stock_only and not is_low:
            continue
        results.append(
            InventorySummaryOut(
                id=inv.id,
                pharmacy_id=inv.pharmacy_id,
                medicine_id=inv.medicine_id,
                medicine_name=med.name if med else None,
                sku=med.sku if med else None,
                min_stock_level=min_level,
                total_available=inv.total_available,
                total_reserved=inv.total_reserved,
                valuation_amount=inv.valuation_amount,
                is_low_stock=is_low,
            )
        )
    return results


@router.get("/valuation")
def get_inventory_valuation(
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    rows = db.query(Inventory).filter(Inventory.pharmacy_id == ctx.pharmacy_id).all()
    total_val = sum((r.valuation_amount for r in rows), Decimal("0.00"))
    total_units = sum(r.total_available for r in rows)
    total_reserved = sum(r.total_reserved for r in rows)
    return {
        "total_valuation_inr": float(total_val),
        "total_available_units": total_units,
        "total_reserved_units": total_reserved,
        "sku_count": len(rows),
    }


@router.post("/adjust", response_model=InventorySummaryOut)
def adjust_inventory_stock(
    payload: StockAdjustmentRequest,
    ctx: AuthContext = Depends(require_permissions("inventory:write")),
    db: Session = Depends(get_db),
):
    inv = adjust_stock(
        db,
        pharmacy_id=ctx.pharmacy_id,
        medicine_id=payload.medicine_id,
        quantity_delta=payload.quantity_delta,
        transaction_type=payload.transaction_type,
        batch_id=payload.batch_id,
        actor_user_id=ctx.user.id,
        notes=payload.notes,
    )
    db.commit()
    db.refresh(inv)
    med = db.get(Medicine, inv.medicine_id)
    min_level = med.min_stock_level if med else 10
    return InventorySummaryOut(
        id=inv.id,
        pharmacy_id=inv.pharmacy_id,
        medicine_id=inv.medicine_id,
        medicine_name=med.name if med else None,
        sku=med.sku if med else None,
        min_stock_level=min_level,
        total_available=inv.total_available,
        total_reserved=inv.total_reserved,
        valuation_amount=inv.valuation_amount,
        is_low_stock=inv.total_available <= min_level,
    )


@router.get("/transactions", response_model=List[InventoryTransactionOut])
def list_inventory_transactions(
    limit: int = 100,
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    return (
        db.query(InventoryTransaction)
        .filter(InventoryTransaction.pharmacy_id == ctx.pharmacy_id)
        .order_by(InventoryTransaction.created_at.desc())
        .limit(limit)
        .all()
    )
