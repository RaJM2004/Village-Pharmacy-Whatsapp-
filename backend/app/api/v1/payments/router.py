import json
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.permissions import AuthContext, require_permissions, require_pharmacy_context
from app.core.security import decrypt_sensitive_value, encrypt_sensitive_value
from app.database.session import get_db
from app.integrations.payments.razorpay_client import razorpay_client
from app.models.billing import Invoice, Payment, Refund
from app.models.customer import Customer
from app.models.order import Order
from app.models.pharmacy import PharmacyPaymentGateway
from app.schemas.operations import (
    PaymentInitiateRequest,
    PaymentOut,
    PaymentVerifyRequest,
    RefundOut,
    RefundRequest,
)
from app.services.realtime_service import realtime_manager

router = APIRouter(prefix="/payments", tags=["Payments & Refunds"])


class PaymentGatewayUpsert(BaseModel):
    provider: str = Field(default="razorpay", pattern="^(razorpay|cashfree|upi_direct)$")
    mode: str = Field(default="test", pattern="^(test|live)$")
    key_id: Optional[str] = None
    key_secret: Optional[str] = None
    webhook_secret: Optional[str] = None
    upi_vpa: Optional[str] = None
    cod_enabled: bool = True
    is_active: bool = True


def _mask_key(key: Optional[str]) -> str:
    if not key:
        return ""
    if len(key) <= 8:
        return "****"
    return f"{key[:6]}••••{key[-4:]}"


def _format_gateway_status(gw: Optional[PharmacyPaymentGateway], request: Request) -> Dict[str, Any]:
    base_url = str(request.base_url).rstrip("/")
    webhook_url = f"{base_url}{settings.API_V1_PREFIX}/payments/webhook/razorpay"
    if not gw:
        env_configured = bool(settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET)
        return {
            "connected": env_configured,
            "provider": "razorpay",
            "mode": "test",
            "masked_key_id": _mask_key(settings.RAZORPAY_KEY_ID),
            "has_key_secret": bool(settings.RAZORPAY_KEY_SECRET),
            "has_webhook_secret": bool(settings.RAZORPAY_WEBHOOK_SECRET),
            "upi_vpa": "",
            "cod_enabled": True,
            "is_active": env_configured,
            "webhook_url": webhook_url,
        }
    is_connected = bool(
        gw.is_active
        and (
            (gw.provider == "upi_direct" and gw.upi_vpa)
            or (gw.key_id and (gw.encrypted_key_secret or settings.RAZORPAY_KEY_SECRET))
        )
    )
    return {
        "connected": is_connected,
        "provider": gw.provider,
        "mode": gw.mode,
        "masked_key_id": _mask_key(gw.key_id),
        "has_key_secret": bool(gw.encrypted_key_secret),
        "has_webhook_secret": bool(gw.encrypted_webhook_secret),
        "upi_vpa": gw.upi_vpa or "",
        "cod_enabled": gw.cod_enabled,
        "is_active": gw.is_active,
        "webhook_url": webhook_url,
    }


@router.get("/gateway")
def get_payment_gateway(
    request: Request,
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    gw = (
        db.query(PharmacyPaymentGateway)
        .filter(PharmacyPaymentGateway.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    return _format_gateway_status(gw, request)


@router.put("/gateway")
def upsert_payment_gateway(
    payload: PaymentGatewayUpsert,
    request: Request,
    ctx: AuthContext = Depends(require_permissions("payment:manage")),
    db: Session = Depends(get_db),
):
    gw = (
        db.query(PharmacyPaymentGateway)
        .filter(PharmacyPaymentGateway.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not gw:
        gw = PharmacyPaymentGateway(
            pharmacy_id=ctx.pharmacy_id,
            provider=payload.provider,
            mode=payload.mode,
            key_id=payload.key_id.strip() if payload.key_id else None,
            upi_vpa=payload.upi_vpa.strip() if payload.upi_vpa else None,
            cod_enabled=payload.cod_enabled,
            is_active=payload.is_active,
        )
        db.add(gw)
    else:
        gw.provider = payload.provider
        gw.mode = payload.mode
        if payload.key_id and payload.key_id.strip():
            gw.key_id = payload.key_id.strip()
        if payload.upi_vpa is not None:
            gw.upi_vpa = payload.upi_vpa.strip() or None
        gw.cod_enabled = payload.cod_enabled
        gw.is_active = payload.is_active

    if payload.key_secret and payload.key_secret.strip():
        gw.encrypted_key_secret = encrypt_sensitive_value(payload.key_secret.strip())
    if payload.webhook_secret and payload.webhook_secret.strip():
        gw.encrypted_webhook_secret = encrypt_sensitive_value(payload.webhook_secret.strip())

    db.commit()
    db.refresh(gw)
    return _format_gateway_status(gw, request)


@router.get("", response_model=List[PaymentOut])
def list_payments(
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    return (
        db.query(Payment)
        .filter(Payment.pharmacy_id == ctx.pharmacy_id)
        .order_by(Payment.created_at.desc())
        .all()
    )


@router.post("/initiate", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def initiate_payment(
    payload: PaymentInitiateRequest,
    ctx: AuthContext = Depends(require_permissions("payment:manage")),
    db: Session = Depends(get_db),
):
    order = (
        db.query(Order)
        .filter(Order.id == payload.order_id, Order.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    if order.requires_prescription and not order.pharmacist_approved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot initiate payment before pharmacist prescription approval",
        )

    customer = db.get(Customer, order.customer_id)
    invoice = (
        db.query(Invoice)
        .filter(Invoice.order_id == order.id, Invoice.is_estimate.is_(False))
        .first()
    )
    owner_gw = (
        db.query(PharmacyPaymentGateway)
        .filter(PharmacyPaymentGateway.pharmacy_id == ctx.pharmacy_id, PharmacyPaymentGateway.is_active.is_(True))
        .first()
    )

    if payload.payment_method == "cod":
        if owner_gw and not owner_gw.cod_enabled:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cash on Delivery is disabled for this pharmacy")
        payment = Payment(
            pharmacy_id=ctx.pharmacy_id,
            order_id=order.id,
            invoice_id=invoice.id if invoice else None,
            provider="cash_on_delivery",
            payment_method="cod",
            amount=order.total_amount,
            status="pending_cod",
        )
    else:
        key_id = owner_gw.key_id if owner_gw else None
        key_secret = (
            decrypt_sensitive_value(owner_gw.encrypted_key_secret)
            if owner_gw and owner_gw.encrypted_key_secret
            else None
        )
        provider_name = owner_gw.provider if owner_gw else "razorpay"
        gw = razorpay_client.create_order_and_link(
            amount_inr=order.total_amount,
            receipt=order.order_number,
            customer_name=customer.full_name if customer else "Customer",
            customer_phone=customer.phone if customer else "9999999999",
            key_id=key_id,
            key_secret=key_secret,
            upi_vpa=owner_gw.upi_vpa if owner_gw else None,
            provider=provider_name,
        )
        payment = Payment(
            pharmacy_id=ctx.pharmacy_id,
            order_id=order.id,
            invoice_id=invoice.id if invoice else None,
            provider=provider_name,
            payment_method=payload.payment_method,
            provider_order_id=gw["provider_order_id"],
            payment_link_url=gw.get("payment_link_url"),
            amount=order.total_amount,
            status="created",
            raw_payload=gw,
        )

    db.add(payment)
    db.commit()
    db.refresh(payment)
    return payment


@router.post("/verify", response_model=PaymentOut)
async def verify_payment(
    payload: PaymentVerifyRequest,
    ctx: AuthContext = Depends(require_permissions("payment:manage")),
    db: Session = Depends(get_db),
):
    payment = (
        db.query(Payment)
        .filter(Payment.id == payload.payment_id, Payment.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not payment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found")

    owner_gw = (
        db.query(PharmacyPaymentGateway)
        .filter(PharmacyPaymentGateway.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    key_secret = (
        decrypt_sensitive_value(owner_gw.encrypted_key_secret)
        if owner_gw and owner_gw.encrypted_key_secret
        else None
    )

    if not razorpay_client.verify_payment_signature(
        provider_order_id=payload.provider_order_id,
        provider_payment_id=payload.provider_payment_id,
        provider_signature=payload.provider_signature,
        key_secret=key_secret,
    ):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid payment signature")

    payment.provider_payment_id = payload.provider_payment_id
    payment.status = "captured"
    if payment.invoice_id:
        inv = db.get(Invoice, payment.invoice_id)
        if inv:
            inv.payment_status = "paid"

    db.commit()
    db.refresh(payment)
    await realtime_manager.broadcast(
        ctx.pharmacy_id,
        "payment_confirmed",
        {"payment_id": str(payment.id), "order_id": str(payment.order_id), "amount": float(payment.amount)},
    )
    return payment


@router.post("/webhook/razorpay")
async def razorpay_webhook(
    request: Request,
    x_razorpay_signature: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    raw_body = await request.body()
    data = json.loads(raw_body.decode("utf-8"))
    event = data.get("event")
    entity = data.get("payload", {}).get("payment", {}).get("entity", {})
    provider_order_id = entity.get("order_id")
    provider_payment_id = entity.get("id")

    payment = (
        db.query(Payment).filter(Payment.provider_order_id == provider_order_id).first()
        if provider_order_id
        else None
    )
    webhook_secret = None
    if payment:
        owner_gw = (
            db.query(PharmacyPaymentGateway)
            .filter(PharmacyPaymentGateway.pharmacy_id == payment.pharmacy_id)
            .first()
        )
        if owner_gw and owner_gw.encrypted_webhook_secret:
            webhook_secret = decrypt_sensitive_value(owner_gw.encrypted_webhook_secret)

    if not razorpay_client.verify_webhook_signature(raw_body, x_razorpay_signature, webhook_secret=webhook_secret):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid webhook signature")

    if payment:
        if event == "payment.captured":
            payment.status = "captured"
            payment.provider_payment_id = provider_payment_id
            payment.verified_via_webhook = True
            if payment.invoice_id:
                inv = db.get(Invoice, payment.invoice_id)
                if inv:
                    inv.payment_status = "paid"
            db.commit()
            await realtime_manager.broadcast(
                payment.pharmacy_id,
                "payment_confirmed",
                {"payment_id": str(payment.id), "order_id": str(payment.order_id)},
            )
        elif event == "payment.failed":
            payment.status = "failed"
            payment.verified_via_webhook = True
            db.commit()

    return {"status": "ok"}


@router.post("/refunds", response_model=RefundOut, status_code=status.HTTP_201_CREATED)
def issue_refund(
    payload: RefundRequest,
    ctx: AuthContext = Depends(require_permissions("payment:manage")),
    db: Session = Depends(get_db),
):
    payment = (
        db.query(Payment)
        .filter(Payment.id == payload.payment_id, Payment.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not payment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found")
    if payload.amount > payment.amount:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Refund exceeds paid amount")

    refund = Refund(
        pharmacy_id=ctx.pharmacy_id,
        payment_id=payment.id,
        amount=payload.amount,
        reason=payload.reason,
        status="processed",
        initiated_by_user_id=ctx.user.id,
    )
    payment.status = "refunded"
    db.add(refund)
    db.commit()
    db.refresh(refund)
    return refund
