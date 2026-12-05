from datetime import date
from decimal import Decimal
from typing import List, Optional, Tuple
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import and_
from sqlalchemy.orm import Session

from app.models.inventory import Inventory, InventoryTransaction
from app.models.medicine import Medicine, MedicineBatch
from app.services.audit_service import create_notification


def recalculate_inventory_summary(db: Session, pharmacy_id: UUID, medicine_id: UUID) -> Inventory:
    today = date.today()
    batches = (
        db.query(MedicineBatch)
        .filter(
            MedicineBatch.pharmacy_id == pharmacy_id,
            MedicineBatch.medicine_id == medicine_id,
            MedicineBatch.is_active.is_(True),
        )
        .all()
    )

    total_available = 0
    total_reserved = 0
    valuation = Decimal("0.00")

    for batch in batches:
        if batch.expiry_date >= today:
            total_available += batch.available_quantity
            total_reserved += batch.reserved_quantity
            valuation += Decimal(batch.available_quantity + batch.reserved_quantity) * batch.purchase_price

    inv = (
        db.query(Inventory)
        .filter(Inventory.pharmacy_id == pharmacy_id, Inventory.medicine_id == medicine_id)
        .first()
    )
    if inv is None:
        inv = Inventory(
            pharmacy_id=pharmacy_id,
            medicine_id=medicine_id,
            total_available=total_available,
            total_reserved=total_reserved,
            valuation_amount=valuation.quantize(Decimal("0.01")),
        )
        db.add(inv)
    else:
        inv.total_available = total_available
        inv.total_reserved = total_reserved
        inv.valuation_amount = valuation.quantize(Decimal("0.01"))

    medicine = db.get(Medicine, medicine_id)
    if medicine and total_available <= medicine.min_stock_level:
        create_notification(
            db,
            pharmacy_id=pharmacy_id,
            category="low_stock",
            title=f"Low Stock Alert: {medicine.name}",
            message=f"{medicine.name} has {total_available} units available (threshold: {medicine.min_stock_level}).",
            severity="warning",
            metadata_json={"medicine_id": str(medicine_id), "available": total_available},
        )

    db.flush()
    return inv


def add_batch_stock(
    db: Session,
    *,
    pharmacy_id: UUID,
    medicine_id: UUID,
    batch_number: str,
    expiry_date: date,
    purchase_quantity: int,
    purchase_price: Decimal,
    mrp: Decimal,
    selling_price: Decimal,
    supplier_id: Optional[UUID] = None,
    manufacturing_date: Optional[date] = None,
    actor_user_id: Optional[UUID] = None,
    reference_type: str = "manual_batch_add",
    reference_id: Optional[UUID] = None,
    notes: Optional[str] = None,
) -> MedicineBatch:
    if purchase_quantity <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Quantity must be positive")

    medicine = (
        db.query(Medicine)
        .filter(Medicine.id == medicine_id, Medicine.pharmacy_id == pharmacy_id)
        .first()
    )
    if not medicine:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medicine not found in pharmacy")

    existing = (
        db.query(MedicineBatch)
        .filter(
            MedicineBatch.pharmacy_id == pharmacy_id,
            MedicineBatch.medicine_id == medicine_id,
            MedicineBatch.batch_number == batch_number,
        )
        .with_for_update()
        .first()
    )

    if existing:
        existing.purchase_quantity += purchase_quantity
        existing.available_quantity += purchase_quantity
        existing.purchase_price = purchase_price
        existing.mrp = mrp
        existing.selling_price = selling_price
        existing.expiry_date = expiry_date
        if supplier_id:
            existing.supplier_id = supplier_id
        batch = existing
    else:
        batch = MedicineBatch(
            pharmacy_id=pharmacy_id,
            medicine_id=medicine_id,
            supplier_id=supplier_id,
            batch_number=batch_number,
            manufacturing_date=manufacturing_date,
            expiry_date=expiry_date,
            purchase_quantity=purchase_quantity,
            available_quantity=purchase_quantity,
            reserved_quantity=0,
            purchase_price=purchase_price,
            mrp=mrp,
            selling_price=selling_price,
        )
        db.add(batch)
        db.flush()

    inv = recalculate_inventory_summary(db, pharmacy_id, medicine_id)
    tx = InventoryTransaction(
        pharmacy_id=pharmacy_id,
        medicine_id=medicine_id,
        batch_id=batch.id,
        transaction_type="stock_in",
        quantity_delta=purchase_quantity,
        balance_after=inv.total_available,
        reference_type=reference_type,
        reference_id=reference_id,
        performed_by_user_id=actor_user_id,
        notes=notes or f"Added stock for batch {batch_number}",
    )
    db.add(tx)
    db.flush()
    return batch


def adjust_stock(
    db: Session,
    *,
    pharmacy_id: UUID,
    medicine_id: UUID,
    quantity_delta: int,
    transaction_type: str,
    batch_id: Optional[UUID] = None,
    actor_user_id: Optional[UUID] = None,
    notes: Optional[str] = None,
) -> Inventory:
    query = db.query(MedicineBatch).filter(
        MedicineBatch.pharmacy_id == pharmacy_id,
        MedicineBatch.medicine_id == medicine_id,
        MedicineBatch.is_active.is_(True),
    )
    if batch_id:
        query = query.filter(MedicineBatch.id == batch_id)
    else:
        query = query.order_by(MedicineBatch.expiry_date.asc(), MedicineBatch.created_at.asc())

    batch = query.with_for_update().first()
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active batch found for medicine")

    new_available = batch.available_quantity + quantity_delta
    if new_available < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Negative stock prohibited. Available in batch {batch.batch_number}: {batch.available_quantity}",
        )

    batch.available_quantity = new_available
    inv = recalculate_inventory_summary(db, pharmacy_id, medicine_id)

    tx = InventoryTransaction(
        pharmacy_id=pharmacy_id,
        medicine_id=medicine_id,
        batch_id=batch.id,
        transaction_type=transaction_type,
        quantity_delta=quantity_delta,
        balance_after=inv.total_available,
        reference_type="manual_adjustment",
        performed_by_user_id=actor_user_id,
        notes=notes,
    )
    db.add(tx)
    db.flush()
    return inv


def reserve_stock_fefo(
    db: Session,
    *,
    pharmacy_id: UUID,
    medicine_id: UUID,
    quantity: int,
    reference_type: str,
    reference_id: UUID,
    actor_user_id: Optional[UUID] = None,
) -> Tuple[UUID, List[Tuple[UUID, int]]]:
    """Atomically reserve non-expired stock using FEFO (First Expiry, First Out)."""
    if quantity <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Quantity must be positive")

    today = date.today()
    batches = (
        db.query(MedicineBatch)
        .filter(
            and_(
                MedicineBatch.pharmacy_id == pharmacy_id,
                MedicineBatch.medicine_id == medicine_id,
                MedicineBatch.is_active.is_(True),
                MedicineBatch.expiry_date >= today,
                MedicineBatch.available_quantity > 0,
            )
        )
        .order_by(MedicineBatch.expiry_date.asc(), MedicineBatch.created_at.asc())
        .with_for_update()
        .all()
    )

    total_avail = sum(b.available_quantity for b in batches)
    if total_avail < quantity:
        medicine = db.get(Medicine, medicine_id)
        med_name = medicine.name if medicine else str(medicine_id)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Insufficient non-expired stock for {med_name}: requested {quantity}, available {total_avail}",
        )

    remaining = quantity
    allocations: List[Tuple[UUID, int]] = []
    for batch in batches:
        if remaining == 0:
            break
        take = min(batch.available_quantity, remaining)
        batch.available_quantity -= take
        batch.reserved_quantity += take
        remaining -= take
        allocations.append((batch.id, take))

    inv = recalculate_inventory_summary(db, pharmacy_id, medicine_id)
    for b_id, taken in allocations:
        db.add(
            InventoryTransaction(
                pharmacy_id=pharmacy_id,
                medicine_id=medicine_id,
                batch_id=b_id,
                transaction_type="reserve",
                quantity_delta=-taken,
                balance_after=inv.total_available,
                reference_type=reference_type,
                reference_id=reference_id,
                performed_by_user_id=actor_user_id,
                notes=f"Reserved {taken} units via FEFO",
            )
        )

    db.flush()
    return allocations[0][0], allocations


def release_reserved_stock(
    db: Session,
    *,
    pharmacy_id: UUID,
    medicine_id: UUID,
    quantity: int,
    batch_id: Optional[UUID],
    reference_type: str,
    reference_id: UUID,
    actor_user_id: Optional[UUID] = None,
) -> None:
    remaining = quantity
    query = db.query(MedicineBatch).filter(
        MedicineBatch.pharmacy_id == pharmacy_id,
        MedicineBatch.medicine_id == medicine_id,
        MedicineBatch.reserved_quantity > 0,
    )
    if batch_id:
        batches = query.filter(MedicineBatch.id == batch_id).with_for_update().all()
        if not batches:
            batches = (
                db.query(MedicineBatch)
                .filter(
                    MedicineBatch.pharmacy_id == pharmacy_id,
                    MedicineBatch.medicine_id == medicine_id,
                    MedicineBatch.reserved_quantity > 0,
                )
                .order_by(MedicineBatch.expiry_date.asc())
                .with_for_update()
                .all()
            )
    else:
        batches = query.order_by(MedicineBatch.expiry_date.asc()).with_for_update().all()

    for batch in batches:
        if remaining <= 0:
            break
        release_qty = min(batch.reserved_quantity, remaining)
        batch.reserved_quantity -= release_qty
        batch.available_quantity += release_qty
        remaining -= release_qty
        inv = recalculate_inventory_summary(db, pharmacy_id, medicine_id)
        db.add(
            InventoryTransaction(
                pharmacy_id=pharmacy_id,
                medicine_id=medicine_id,
                batch_id=batch.id,
                transaction_type="release_reservation",
                quantity_delta=release_qty,
                balance_after=inv.total_available,
                reference_type=reference_type,
                reference_id=reference_id,
                performed_by_user_id=actor_user_id,
                notes=f"Released {release_qty} reserved units",
            )
        )
    db.flush()


def commit_reserved_stock(
    db: Session,
    *,
    pharmacy_id: UUID,
    medicine_id: UUID,
    quantity: int,
    batch_id: Optional[UUID],
    reference_type: str,
    reference_id: UUID,
    actor_user_id: Optional[UUID] = None,
) -> None:
    remaining = quantity
    batches = (
        db.query(MedicineBatch)
        .filter(
            MedicineBatch.pharmacy_id == pharmacy_id,
            MedicineBatch.medicine_id == medicine_id,
            MedicineBatch.reserved_quantity > 0,
        )
        .order_by(MedicineBatch.expiry_date.asc())
        .with_for_update()
        .all()
    )
    if batch_id:
        batches.sort(key=lambda b: 0 if b.id == batch_id else 1)

    for batch in batches:
        if remaining <= 0:
            break
        commit_qty = min(batch.reserved_quantity, remaining)
        batch.reserved_quantity -= commit_qty
        remaining -= commit_qty
        inv = recalculate_inventory_summary(db, pharmacy_id, medicine_id)
        db.add(
            InventoryTransaction(
                pharmacy_id=pharmacy_id,
                medicine_id=medicine_id,
                batch_id=batch.id,
                transaction_type="sale",
                quantity_delta=-commit_qty,
                balance_after=inv.total_available,
                reference_type=reference_type,
                reference_id=reference_id,
                performed_by_user_id=actor_user_id,
                notes=f"Committed sale of {commit_qty} units",
            )
        )
    db.flush()
