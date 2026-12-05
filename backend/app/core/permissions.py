from dataclasses import dataclass
from typing import Iterable, Optional, Set
from uuid import UUID

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.security import decode_token
from app.database.session import get_db
from app.models.auth import User, UserRole
from app.models.pharmacy import Pharmacy, PharmacyStaff

ROLE_SUPER_ADMIN = "super_admin"
ROLE_PHARMACY_OWNER = "pharmacy_owner"
ROLE_PHARMACIST = "pharmacist"
ROLE_PHARMACY_STAFF = "pharmacy_staff"
ROLE_DELIVERY_PARTNER = "delivery_partner"
ROLE_CUSTOMER = "customer"

ALL_ROLES = [
    ROLE_SUPER_ADMIN,
    ROLE_PHARMACY_OWNER,
    ROLE_PHARMACIST,
    ROLE_PHARMACY_STAFF,
    ROLE_DELIVERY_PARTNER,
    ROLE_CUSTOMER,
]

ROLE_DEFAULT_PERMISSIONS: dict[str, Set[str]] = {
    ROLE_SUPER_ADMIN: {"*"},
    ROLE_PHARMACY_OWNER: {
        "pharmacy:read",
        "pharmacy:write",
        "staff:manage",
        "inventory:read",
        "inventory:write",
        "medicine:read",
        "medicine:write",
        "supplier:manage",
        "purchase:manage",
        "customer:read",
        "customer:write",
        "prescription:read",
        "order:read",
        "order:write",
        "booking:manage",
        "billing:manage",
        "payment:manage",
        "delivery:manage",
        "whatsapp:manage",
        "ai:use",
        "analytics:read",
    },
    ROLE_PHARMACIST: {
        "pharmacy:read",
        "inventory:read",
        "inventory:write",
        "medicine:read",
        "medicine:write",
        "customer:read",
        "prescription:read",
        "prescription:review",
        "prescription:approve",
        "order:read",
        "order:write",
        "order:approve",
        "booking:manage",
        "billing:manage",
        "whatsapp:manage",
        "ai:use",
        "analytics:read",
    },
    ROLE_PHARMACY_STAFF: {
        "pharmacy:read",
        "inventory:read",
        "inventory:write",
        "medicine:read",
        "supplier:manage",
        "purchase:manage",
        "customer:read",
        "customer:write",
        "prescription:read",
        "order:read",
        "order:write",
        "booking:manage",
        "billing:manage",
        "delivery:manage",
        "whatsapp:manage",
        "ai:use",
    },
    ROLE_DELIVERY_PARTNER: {
        "delivery:read",
        "delivery:update",
        "order:read",
    },
    ROLE_CUSTOMER: {
        "customer:self",
        "medicine:read",
        "prescription:upload",
        "order:self",
        "booking:self",
        "payment:self",
    },
}

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


@dataclass
class AuthContext:
    user: User
    roles: Set[str]
    permissions: Set[str]
    pharmacy_id: Optional[UUID]

    def has_role(self, role: str) -> bool:
        return role in self.roles or ROLE_SUPER_ADMIN in self.roles

    def has_permission(self, permission: str) -> bool:
        if "*" in self.permissions or ROLE_SUPER_ADMIN in self.roles:
            return True
        return permission in self.permissions


def _resolve_user_permissions(roles: Iterable[str]) -> Set[str]:
    perms: Set[str] = set()
    for role in roles:
        perms.update(ROLE_DEFAULT_PERMISSIONS.get(role, set()))
    return perms


def get_current_auth(
    token: str = Depends(oauth2_scheme),
    x_pharmacy_id: Optional[str] = Header(default=None, alias="X-Pharmacy-ID"),
    db: Session = Depends(get_db),
) -> AuthContext:
    payload = decode_token(token)
    if not payload or payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id_str = payload.get("sub")
    try:
        user_uuid = UUID(str(user_id_str))
    except (TypeError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject")

    user = db.get(User, user_uuid)
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Inactive or unknown user")

    user_roles = db.query(UserRole).filter(UserRole.user_id == user.id).all()
    role_names: Set[str] = set()
    allowed_pharmacy_ids: Set[UUID] = set()

    for ur in user_roles:
        if ur.role:
            role_names.add(ur.role.name)
        if ur.pharmacy_id:
            allowed_pharmacy_ids.add(ur.pharmacy_id)

    if not role_names and payload.get("roles"):
        role_names.update(payload.get("roles", []))

    staff_rows = db.query(PharmacyStaff).filter(
        PharmacyStaff.user_id == user.id, PharmacyStaff.is_active.is_(True)
    ).all()
    for s in staff_rows:
        allowed_pharmacy_ids.add(s.pharmacy_id)
        if s.is_licensed_pharmacist:
            role_names.add(ROLE_PHARMACIST)

    owned = db.query(Pharmacy).filter(Pharmacy.owner_user_id == user.id).all()
    for p in owned:
        allowed_pharmacy_ids.add(p.id)

    if user.default_pharmacy_id:
        allowed_pharmacy_ids.add(user.default_pharmacy_id)

    resolved_pharmacy_id: Optional[UUID] = None
    if x_pharmacy_id:
        try:
            requested_pid = UUID(x_pharmacy_id)
        except ValueError:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid X-Pharmacy-ID header")
        if ROLE_SUPER_ADMIN not in role_names and requested_pid not in allowed_pharmacy_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-tenant pharmacy access denied",
            )
        resolved_pharmacy_id = requested_pid
    elif payload.get("pharmacy_id"):
        try:
            resolved_pharmacy_id = UUID(str(payload["pharmacy_id"]))
        except ValueError:
            resolved_pharmacy_id = user.default_pharmacy_id
    else:
        resolved_pharmacy_id = user.default_pharmacy_id or (next(iter(allowed_pharmacy_ids), None))

    permissions = _resolve_user_permissions(role_names)
    return AuthContext(
        user=user,
        roles=role_names,
        permissions=permissions,
        pharmacy_id=resolved_pharmacy_id,
    )


def require_pharmacy_context(ctx: AuthContext = Depends(get_current_auth)) -> AuthContext:
    if not ctx.pharmacy_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Pharmacy tenant context is required",
        )
    return ctx


def require_roles(*allowed_roles: str):
    def _dependency(ctx: AuthContext = Depends(get_current_auth)) -> AuthContext:
        if ROLE_SUPER_ADMIN in ctx.roles:
            return ctx
        if not any(role in ctx.roles for role in allowed_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires one of roles: {', '.join(allowed_roles)}",
            )
        return ctx

    return _dependency


def require_permissions(*required_perms: str):
    def _dependency(ctx: AuthContext = Depends(get_current_auth)) -> AuthContext:
        for perm in required_perms:
            if not ctx.has_permission(perm):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Missing required permission: {perm}",
                )
        return ctx

    return _dependency
