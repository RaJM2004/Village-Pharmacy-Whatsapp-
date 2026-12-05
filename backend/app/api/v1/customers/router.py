from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.permissions import AuthContext, require_permissions, require_pharmacy_context
from app.database.session import get_db
from app.models.customer import Customer, CustomerAddress
from app.schemas.order import (
    CustomerAddressCreate,
    CustomerAddressOut,
    CustomerCreate,
    CustomerOut,
    CustomerUpdate,
)

router = APIRouter(prefix="/customers", tags=["Customers"])


@router.get("", response_model=List[CustomerOut])
def list_customers(
    q: Optional[str] = None,
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    query = db.query(Customer).filter(Customer.pharmacy_id == ctx.pharmacy_id)
    if q:
        pat = f"%{q.strip()}%"
        query = query.filter(or_(Customer.full_name.ilike(pat), Customer.phone.ilike(pat)))
    return query.order_by(Customer.created_at.desc()).all()


@router.post("", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
def create_customer(
    payload: CustomerCreate,
    ctx: AuthContext = Depends(require_permissions("customer:write")),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(Customer)
        .filter(Customer.pharmacy_id == ctx.pharmacy_id, Customer.phone == payload.phone)
        .first()
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Customer phone already exists")
    customer = Customer(pharmacy_id=ctx.pharmacy_id, **payload.model_dump())
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


@router.get("/{customer_id}", response_model=CustomerOut)
def get_customer(
    customer_id: UUID,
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
    return customer


@router.patch("/{customer_id}", response_model=CustomerOut)
def update_customer(
    customer_id: UUID,
    payload: CustomerUpdate,
    ctx: AuthContext = Depends(require_permissions("customer:write")),
    db: Session = Depends(get_db),
):
    customer = (
        db.query(Customer)
        .filter(Customer.id == customer_id, Customer.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(customer, field, value)
    db.commit()
    db.refresh(customer)
    return customer


@router.post("/{customer_id}/addresses", response_model=CustomerAddressOut, status_code=status.HTTP_201_CREATED)
def add_customer_address(
    customer_id: UUID,
    payload: CustomerAddressCreate,
    ctx: AuthContext = Depends(require_permissions("customer:write")),
    db: Session = Depends(get_db),
):
    customer = (
        db.query(Customer)
        .filter(Customer.id == customer_id, Customer.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")

    if payload.is_default:
        db.query(CustomerAddress).filter(CustomerAddress.customer_id == customer.id).update(
            {"is_default": False}
        )

    addr = CustomerAddress(
        pharmacy_id=ctx.pharmacy_id,
        customer_id=customer.id,
        **payload.model_dump(),
    )
    db.add(addr)
    db.commit()
    db.refresh(addr)
    return addr
