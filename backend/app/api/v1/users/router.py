from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.permissions import ALL_ROLES, AuthContext, get_current_auth
from app.database.session import get_db
from app.schemas.auth import UserOut

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserOut)
def read_profile(ctx: AuthContext = Depends(get_current_auth)):
    return UserOut(
        id=ctx.user.id,
        email=ctx.user.email,
        phone=ctx.user.phone,
        full_name=ctx.user.full_name,
        is_active=ctx.user.is_active,
        is_verified=ctx.user.is_verified,
        default_pharmacy_id=ctx.user.default_pharmacy_id,
        roles=sorted(ctx.roles),
        created_at=ctx.user.created_at,
    )


@router.get("/roles", response_model=List[str])
def list_available_roles(_: AuthContext = Depends(get_current_auth), __: Session = Depends(get_db)):
    return ALL_ROLES
