from typing import List
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.permissions import (
    ALL_ROLES,
    ROLE_PHARMACY_OWNER,
    AuthContext,
    get_current_auth,
)
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.database.session import get_db
from app.models.auth import Role, User, UserRole
from app.models.pharmacy import Pharmacy, PharmacyStaff
from app.schemas.auth import (
    LoginRequest,
    RefreshTokenRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _ensure_role(db: Session, role_name: str) -> Role:
    role = db.query(Role).filter(Role.name == role_name).first()
    if not role:
        role = Role(name=role_name, description=f"Default {role_name} role")
        db.add(role)
        db.flush()
    return role


def _build_user_out(user: User, roles: List[str]) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        phone=user.phone,
        full_name=user.full_name,
        is_active=user.is_active,
        is_verified=user.is_verified,
        default_pharmacy_id=user.default_pharmacy_id,
        roles=roles,
        created_at=user.created_at,
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if payload.role not in ALL_ROLES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported role")
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    if payload.phone and db.query(User).filter(User.phone == payload.phone).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Phone already registered")

    user = User(
        email=payload.email.lower(),
        phone=payload.phone,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()

    pharmacy_id: UUID | None = None
    if payload.role == ROLE_PHARMACY_OWNER and payload.pharmacy_name:
        slug_base = payload.pharmacy_name.lower().replace(" ", "-")[:60]
        slug = f"{slug_base}-{uuid4().hex[:6]}"
        pharmacy = Pharmacy(
            name=payload.pharmacy_name,
            slug=slug,
            owner_user_id=user.id,
            phone=payload.phone or "9999999999",
            email=user.email,
            address_line1=payload.address_line1 or "Main Market Road",
            city=payload.city or "Bengaluru",
            state=payload.state or "Karnataka",
            postal_code=payload.postal_code or "560001",
            drug_license_number=payload.drug_license_number or f"DL-{uuid4().hex[:8].upper()}",
        )
        db.add(pharmacy)
        db.flush()
        pharmacy_id = pharmacy.id
        user.default_pharmacy_id = pharmacy.id
        db.add(
            PharmacyStaff(
                pharmacy_id=pharmacy.id,
                user_id=user.id,
                staff_role=ROLE_PHARMACY_OWNER,
                is_licensed_pharmacist=False,
            )
        )

    role_obj = _ensure_role(db, payload.role)
    db.add(UserRole(user_id=user.id, role_id=role_obj.id, pharmacy_id=pharmacy_id))
    db.commit()
    db.refresh(user)

    roles = [payload.role]
    claims = {"roles": roles, "pharmacy_id": str(pharmacy_id) if pharmacy_id else None}
    return TokenResponse(
        access_token=create_access_token(str(user.id), claims),
        refresh_token=create_refresh_token(str(user.id), claims),
        user=_build_user_out(user, roles),
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is inactive")

    roles = [ur.role.name for ur in user.user_roles if ur.role]
    pharmacy_id = user.default_pharmacy_id
    if not pharmacy_id:
        for ur in user.user_roles:
            if ur.pharmacy_id:
                pharmacy_id = ur.pharmacy_id
                break

    claims = {"roles": roles, "pharmacy_id": str(pharmacy_id) if pharmacy_id else None}
    return TokenResponse(
        access_token=create_access_token(str(user.id), claims),
        refresh_token=create_refresh_token(str(user.id), claims),
        user=_build_user_out(user, roles),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshTokenRequest, db: Session = Depends(get_db)):
    decoded = decode_token(payload.refresh_token)
    if not decoded or decoded.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    user = db.get(User, UUID(str(decoded["sub"])))
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    roles = [ur.role.name for ur in user.user_roles if ur.role]
    claims = {
        "roles": roles,
        "pharmacy_id": str(user.default_pharmacy_id) if user.default_pharmacy_id else None,
    }
    return TokenResponse(
        access_token=create_access_token(str(user.id), claims),
        refresh_token=create_refresh_token(str(user.id), claims),
        user=_build_user_out(user, roles),
    )


@router.get("/me", response_model=UserOut)
def get_me(ctx: AuthContext = Depends(get_current_auth)):
    return _build_user_out(ctx.user, sorted(ctx.roles))
