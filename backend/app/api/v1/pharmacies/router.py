from typing import List
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.permissions import (
    ROLE_PHARMACY_OWNER,
    AuthContext,
    get_current_auth,
    require_permissions,
    require_pharmacy_context,
)
from app.core.security import hash_password
from app.database.session import get_db
from app.models.auth import Role, User, UserRole
from app.models.pharmacy import Pharmacy, PharmacyStaff
from app.schemas.auth import (
    PharmacyCreate,
    PharmacyOut,
    PharmacyUpdate,
    StaffCreateRequest,
    StaffOut,
)

router = APIRouter(prefix="/pharmacies", tags=["Pharmacies & Staff"])


@router.post("", response_model=PharmacyOut, status_code=status.HTTP_201_CREATED)
def create_pharmacy(
    payload: PharmacyCreate,
    ctx: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    slug = payload.slug or f"{payload.name.lower().replace(' ', '-')[:50]}-{uuid4().hex[:6]}"
    pharmacy = Pharmacy(
        name=payload.name,
        slug=slug,
        owner_user_id=ctx.user.id,
        phone=payload.phone,
        email=payload.email,
        address_line1=payload.address_line1,
        address_line2=payload.address_line2,
        city=payload.city,
        state=payload.state,
        postal_code=payload.postal_code,
        country=payload.country,
        drug_license_number=payload.drug_license_number,
        gstin=payload.gstin,
        operating_hours=payload.operating_hours,
        delivery_radius_km=payload.delivery_radius_km,
    )
    db.add(pharmacy)
    db.flush()

    if not ctx.user.default_pharmacy_id:
        ctx.user.default_pharmacy_id = pharmacy.id

    role = db.query(Role).filter(Role.name == ROLE_PHARMACY_OWNER).first()
    if not role:
        role = Role(name=ROLE_PHARMACY_OWNER)
        db.add(role)
        db.flush()

    db.add(UserRole(user_id=ctx.user.id, role_id=role.id, pharmacy_id=pharmacy.id))
    db.add(
        PharmacyStaff(
            pharmacy_id=pharmacy.id,
            user_id=ctx.user.id,
            staff_role=ROLE_PHARMACY_OWNER,
            is_licensed_pharmacist=False,
        )
    )
    db.commit()
    db.refresh(pharmacy)
    return pharmacy


@router.get("/current", response_model=PharmacyOut)
def get_current_pharmacy(
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    pharmacy = db.get(Pharmacy, ctx.pharmacy_id)
    if not pharmacy:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pharmacy not found")
    return pharmacy


@router.patch("/current", response_model=PharmacyOut)
def update_current_pharmacy(
    payload: PharmacyUpdate,
    ctx: AuthContext = Depends(require_permissions("pharmacy:write")),
    db: Session = Depends(get_db),
):
    if not ctx.pharmacy_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Pharmacy context required")
    pharmacy = db.get(Pharmacy, ctx.pharmacy_id)
    if not pharmacy:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pharmacy not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(pharmacy, field, value)
    db.commit()
    db.refresh(pharmacy)
    return pharmacy


@router.get("/staff", response_model=List[StaffOut])
def list_staff(
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    staff_rows = db.query(PharmacyStaff).filter(PharmacyStaff.pharmacy_id == ctx.pharmacy_id).all()
    result: List[StaffOut] = []
    for row in staff_rows:
        user = db.get(User, row.user_id)
        result.append(
            StaffOut(
                id=row.id,
                pharmacy_id=row.pharmacy_id,
                user_id=row.user_id,
                staff_role=row.staff_role,
                pharmacist_registration_number=row.pharmacist_registration_number,
                is_licensed_pharmacist=row.is_licensed_pharmacist,
                is_active=row.is_active,
                notes=row.notes,
                user_email=user.email if user else None,
                user_name=user.full_name if user else None,
            )
        )
    return result


@router.post("/staff", response_model=StaffOut, status_code=status.HTTP_201_CREATED)
def add_staff_member(
    payload: StaffCreateRequest,
    ctx: AuthContext = Depends(require_permissions("staff:manage")),
    db: Session = Depends(get_db),
):
    if not ctx.pharmacy_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Pharmacy context required")

    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user:
        user = User(
            email=payload.email.lower(),
            phone=payload.phone,
            full_name=payload.full_name,
            hashed_password=hash_password(payload.password),
            default_pharmacy_id=ctx.pharmacy_id,
            is_active=True,
            is_verified=True,
        )
        db.add(user)
        db.flush()

    existing_staff = (
        db.query(PharmacyStaff)
        .filter(PharmacyStaff.pharmacy_id == ctx.pharmacy_id, PharmacyStaff.user_id == user.id)
        .first()
    )
    if existing_staff:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User is already staff in this pharmacy")

    role = db.query(Role).filter(Role.name == payload.staff_role).first()
    if not role:
        role = Role(name=payload.staff_role)
        db.add(role)
        db.flush()

    db.add(UserRole(user_id=user.id, role_id=role.id, pharmacy_id=ctx.pharmacy_id))
    staff = PharmacyStaff(
        pharmacy_id=ctx.pharmacy_id,
        user_id=user.id,
        staff_role=payload.staff_role,
        pharmacist_registration_number=payload.pharmacist_registration_number,
        is_licensed_pharmacist=payload.is_licensed_pharmacist or payload.staff_role == "pharmacist",
        notes=payload.notes,
    )
    db.add(staff)
    db.commit()
    db.refresh(staff)

    return StaffOut(
        id=staff.id,
        pharmacy_id=staff.pharmacy_id,
        user_id=staff.user_id,
        staff_role=staff.staff_role,
        pharmacist_registration_number=staff.pharmacist_registration_number,
        is_licensed_pharmacist=staff.is_licensed_pharmacist,
        is_active=staff.is_active,
        notes=staff.notes,
        user_email=user.email,
        user_name=user.full_name,
    )


@router.delete("/staff/{staff_id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_staff(
    staff_id: UUID,
    ctx: AuthContext = Depends(require_permissions("staff:manage")),
    db: Session = Depends(get_db),
):
    staff = (
        db.query(PharmacyStaff)
        .filter(PharmacyStaff.id == staff_id, PharmacyStaff.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not staff:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Staff record not found")
    staff.is_active = False
    db.commit()
