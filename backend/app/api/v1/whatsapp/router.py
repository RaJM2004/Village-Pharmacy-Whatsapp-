import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.pharmacy_agent import run_pharmacy_agent
from app.core.config import settings
from app.core.permissions import AuthContext, require_permissions, require_pharmacy_context
from app.core.security import decrypt_sensitive_value, encrypt_sensitive_value
from app.database.session import get_db
from app.integrations.whatsapp.client import whatsapp_client
from app.models.customer import Customer
from app.models.pharmacy import Pharmacy
from app.models.whatsapp import (
    Conversation,
    WhatsAppAccount,
    WhatsAppMessage,
    WhatsAppTemplate,
)
from app.schemas.operations import WhatsAppMessageOut, WhatsAppSendRequest
from app.services.realtime_service import realtime_manager
from app.workers.runner import enqueue_notification_job

router = APIRouter(prefix="/whatsapp", tags=["WhatsApp Cloud API"])


class TemplateCreate(BaseModel):
    name: str
    category: str = "UTILITY"
    language: str = "en"
    body_text: str


class WhatsAppAccountUpsert(BaseModel):
    phone_number_id: str = Field(min_length=4, max_length=128)
    business_account_id: str = Field(min_length=4, max_length=128)
    display_phone_number: str = Field(min_length=6, max_length=32)
    access_token: Optional[str] = None
    app_secret: Optional[str] = None
    verify_token: Optional[str] = None
    is_active: bool = True


def _format_account_status(account: Optional[WhatsAppAccount], request: Request) -> Dict[str, Any]:
    base_url = str(request.base_url).rstrip("/")
    webhook_url = f"{base_url}{settings.API_V1_PREFIX}/whatsapp/webhook"
    if not account:
        return {
            "connected": False,
            "phone_number_id": settings.WHATSAPP_PHONE_NUMBER_ID or "",
            "business_account_id": settings.WHATSAPP_BUSINESS_ACCOUNT_ID or "",
            "display_phone_number": "",
            "verify_token": settings.WHATSAPP_VERIFY_TOKEN,
            "has_access_token": bool(settings.WHATSAPP_ACCESS_TOKEN),
            "has_app_secret": bool(settings.WHATSAPP_APP_SECRET),
            "is_active": False,
            "webhook_url": webhook_url,
        }
    return {
        "connected": bool(account.is_active and account.phone_number_id),
        "phone_number_id": account.phone_number_id,
        "business_account_id": account.business_account_id,
        "display_phone_number": account.display_phone_number,
        "verify_token": account.verify_token or settings.WHATSAPP_VERIFY_TOKEN,
        "has_access_token": bool(account.encrypted_access_token or settings.WHATSAPP_ACCESS_TOKEN),
        "has_app_secret": bool(account.encrypted_app_secret or settings.WHATSAPP_APP_SECRET),
        "is_active": account.is_active,
        "webhook_url": webhook_url,
    }


@router.get("/account")
def get_whatsapp_account(
    request: Request,
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    account = (
        db.query(WhatsAppAccount)
        .filter(WhatsAppAccount.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    return _format_account_status(account, request)


@router.put("/account")
def connect_whatsapp_account(
    payload: WhatsAppAccountUpsert,
    request: Request,
    ctx: AuthContext = Depends(require_permissions("whatsapp:manage")),
    db: Session = Depends(get_db),
):
    conflict = (
        db.query(WhatsAppAccount)
        .filter(
            WhatsAppAccount.phone_number_id == payload.phone_number_id,
            WhatsAppAccount.pharmacy_id != ctx.pharmacy_id,
        )
        .first()
    )
    if conflict:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This WhatsApp Phone Number ID is already linked to another pharmacy",
        )

    account = (
        db.query(WhatsAppAccount)
        .filter(WhatsAppAccount.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not account:
        account = WhatsAppAccount(
            pharmacy_id=ctx.pharmacy_id,
            phone_number_id=payload.phone_number_id.strip(),
            business_account_id=payload.business_account_id.strip(),
            display_phone_number=payload.display_phone_number.strip(),
            verify_token=(payload.verify_token or settings.WHATSAPP_VERIFY_TOKEN).strip(),
            is_active=payload.is_active,
        )
        db.add(account)
    else:
        account.phone_number_id = payload.phone_number_id.strip()
        account.business_account_id = payload.business_account_id.strip()
        account.display_phone_number = payload.display_phone_number.strip()
        if payload.verify_token:
            account.verify_token = payload.verify_token.strip()
        account.is_active = payload.is_active

    if payload.access_token and payload.access_token.strip():
        account.encrypted_access_token = encrypt_sensitive_value(payload.access_token.strip())
    if payload.app_secret and payload.app_secret.strip():
        account.encrypted_app_secret = encrypt_sensitive_value(payload.app_secret.strip())

    db.commit()
    db.refresh(account)
    return _format_account_status(account, request)


@router.post("/account/test")
async def test_whatsapp_connection(
    ctx: AuthContext = Depends(require_permissions("whatsapp:manage")),
    db: Session = Depends(get_db),
):
    account = (
        db.query(WhatsAppAccount)
        .filter(WhatsAppAccount.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not account:
        return await whatsapp_client.test_connection(
            phone_number_id=settings.WHATSAPP_PHONE_NUMBER_ID,
            access_token=settings.WHATSAPP_ACCESS_TOKEN,
        )
    token = (
        decrypt_sensitive_value(account.encrypted_access_token)
        if account.encrypted_access_token
        else settings.WHATSAPP_ACCESS_TOKEN
    )
    return await whatsapp_client.test_connection(
        phone_number_id=account.phone_number_id,
        access_token=token,
    )


@router.get("/webhook")
def verify_whatsapp_webhook(
    hub_mode: Optional[str] = Query(default=None, alias="hub.mode"),
    hub_verify_token: Optional[str] = Query(default=None, alias="hub.verify_token"),
    hub_challenge: Optional[str] = Query(default=None, alias="hub.challenge"),
    db: Session = Depends(get_db),
):
    if hub_mode == "subscribe" and hub_verify_token:
        if hub_verify_token == settings.WHATSAPP_VERIFY_TOKEN:
            return Response(content=hub_challenge or "", media_type="text/plain")
        matched = (
            db.query(WhatsAppAccount)
            .filter(WhatsAppAccount.verify_token == hub_verify_token, WhatsAppAccount.is_active.is_(True))
            .first()
        )
        if matched:
            return Response(content=hub_challenge or "", media_type="text/plain")
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Webhook verification failed")


@router.post("/webhook")
async def receive_whatsapp_webhook(
    request: Request,
    x_hub_signature_256: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    raw_body = await request.body()
    payload: Dict[str, Any] = json.loads(raw_body.decode("utf-8"))

    # Resolve app_secret from pharmacy's WhatsAppAccount if present
    first_pn_id = None
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            first_pn_id = change.get("value", {}).get("metadata", {}).get("phone_number_id")
            if first_pn_id:
                break
        if first_pn_id:
            break

    matched_acc = (
        db.query(WhatsAppAccount).filter(WhatsAppAccount.phone_number_id == first_pn_id).first()
        if first_pn_id
        else None
    )
    app_secret = (
        decrypt_sensitive_value(matched_acc.encrypted_app_secret)
        if matched_acc and matched_acc.encrypted_app_secret
        else None
    )

    if not whatsapp_client.verify_webhook_signature(raw_body, x_hub_signature_256, app_secret=app_secret):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Meta webhook signature")

    processed_messages = 0

    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            metadata = value.get("metadata", {})
            phone_number_id = metadata.get("phone_number_id")

            wa_account = (
                db.query(WhatsAppAccount)
                .filter(WhatsAppAccount.phone_number_id == phone_number_id)
                .first()
                if phone_number_id
                else None
            )
            pharmacy = (
                db.get(Pharmacy, wa_account.pharmacy_id)
                if wa_account
                else db.query(Pharmacy).filter(Pharmacy.is_active.is_(True)).first()
            )
            if not pharmacy:
                continue

            wa_access_token = (
                decrypt_sensitive_value(wa_account.encrypted_access_token)
                if wa_account and wa_account.encrypted_access_token
                else None
            )

            for st in value.get("statuses", []):
                wamid = st.get("id")
                existing_msg = db.query(WhatsAppMessage).filter(WhatsAppMessage.wa_message_id == wamid).first()
                if existing_msg:
                    existing_msg.delivery_status = st.get("status", existing_msg.delivery_status)

            contacts = value.get("contacts", [])
            contact_name = contacts[0].get("profile", {}).get("name") if contacts else None

            for msg in value.get("messages", []):
                wamid = msg.get("id")
                if wamid and db.query(WhatsAppMessage).filter(WhatsAppMessage.wa_message_id == wamid).first():
                    continue

                sender_phone = msg.get("from", "")
                msg_type = msg.get("type", "text")
                text_body = ""
                if msg_type == "text":
                    text_body = msg.get("text", {}).get("body", "")
                elif msg_type == "interactive":
                    inter = msg.get("interactive", {})
                    text_body = (
                        inter.get("button_reply", {}).get("title")
                        or inter.get("list_reply", {}).get("title")
                        or "Interactive selection"
                    )
                elif msg_type in ("image", "document"):
                    text_body = msg.get(msg_type, {}).get("caption") or f"Uploaded {msg_type}"
                elif msg_type == "audio":
                    text_body = "Voice message received"

                customer = (
                    db.query(Customer)
                    .filter(Customer.pharmacy_id == pharmacy.id, Customer.phone == sender_phone)
                    .first()
                )
                if not customer:
                    customer = Customer(
                        pharmacy_id=pharmacy.id,
                        full_name=contact_name or f"WhatsApp User {sender_phone[-4:]}",
                        phone=sender_phone,
                        whatsapp_wa_id=sender_phone,
                        whatsapp_opt_in=True,
                    )
                    db.add(customer)
                    db.flush()

                conv = (
                    db.query(Conversation)
                    .filter(Conversation.pharmacy_id == pharmacy.id, Conversation.customer_id == customer.id)
                    .first()
                )
                if not conv:
                    conv = Conversation(
                        pharmacy_id=pharmacy.id,
                        customer_id=customer.id,
                        channel="whatsapp",
                        status="active",
                    )
                    db.add(conv)
                    db.flush()

                conv.last_customer_message_at = datetime.now(timezone.utc)
                inbound_msg = WhatsAppMessage(
                    pharmacy_id=pharmacy.id,
                    conversation_id=conv.id,
                    wa_message_id=wamid,
                    direction="inbound",
                    message_type=msg_type,
                    content=text_body,
                    delivery_status="received",
                )
                db.add(inbound_msg)
                db.flush()

                agent_result = run_pharmacy_agent(
                    db,
                    pharmacy_id=pharmacy.id,
                    message=text_body,
                    customer_id=customer.id,
                    conversation_id=conv.id,
                    language=customer.preferred_language,
                )
                reply_text = agent_result.get("reply_text", "Thank you for contacting Village One Pharmacy.")
                out_resp = await whatsapp_client.send_text_message(
                    to_phone=sender_phone,
                    body=reply_text,
                    phone_number_id=phone_number_id or (wa_account.phone_number_id if wa_account else None),
                    access_token=wa_access_token,
                )
                out_wamid = (out_resp.get("messages") or [{}])[0].get("id")
                db.add(
                    WhatsAppMessage(
                        pharmacy_id=pharmacy.id,
                        conversation_id=conv.id,
                        wa_message_id=out_wamid,
                        direction="outbound",
                        message_type="text",
                        content=reply_text,
                        delivery_status="sent",
                    )
                )
                processed_messages += 1
                await realtime_manager.broadcast(
                    pharmacy.id,
                    "whatsapp_message",
                    {"customer_id": str(customer.id), "conversation_id": str(conv.id), "content": text_body},
                )

    db.commit()
    return {"status": "ok", "processed_messages": processed_messages}


@router.get("/conversations")
def list_conversations(
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    convs = (
        db.query(Conversation)
        .filter(Conversation.pharmacy_id == ctx.pharmacy_id)
        .order_by(Conversation.updated_at.desc())
        .all()
    )
    out = []
    for c in convs:
        cust = db.get(Customer, c.customer_id)
        out.append(
            {
                "id": str(c.id),
                "customer_id": str(c.customer_id),
                "customer_name": cust.full_name if cust else "Unknown",
                "customer_phone": cust.phone if cust else "",
                "status": c.status,
                "last_customer_message_at": c.last_customer_message_at,
            }
        )
    return out


@router.get("/conversations/{conversation_id}/messages", response_model=List[WhatsAppMessageOut])
def list_conversation_messages(
    conversation_id: UUID,
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    return (
        db.query(WhatsAppMessage)
        .filter(
            WhatsAppMessage.pharmacy_id == ctx.pharmacy_id,
            WhatsAppMessage.conversation_id == conversation_id,
        )
        .order_by(WhatsAppMessage.created_at.asc())
        .all()
    )


@router.post("/send", response_model=WhatsAppMessageOut)
async def send_whatsapp_message(
    payload: WhatsAppSendRequest,
    ctx: AuthContext = Depends(require_permissions("whatsapp:manage")),
    db: Session = Depends(get_db),
):
    customer = (
        db.query(Customer)
        .filter(Customer.id == payload.customer_id, Customer.pharmacy_id == ctx.pharmacy_id)
        .first()
    )
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")
    if not customer.whatsapp_opt_in:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Customer has opted out of WhatsApp")

    conv = (
        db.query(Conversation)
        .filter(Conversation.pharmacy_id == ctx.pharmacy_id, Conversation.customer_id == customer.id)
        .first()
    )
    if not conv:
        conv = Conversation(pharmacy_id=ctx.pharmacy_id, customer_id=customer.id)
        db.add(conv)
        db.flush()

    if payload.message_type != "template" and conv.last_customer_message_at:
        last_msg_at = conv.last_customer_message_at
        if last_msg_at.tzinfo is None:
            last_msg_at = last_msg_at.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) - last_msg_at > timedelta(hours=24):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="24-hour WhatsApp session window expired; use an approved template message",
            )

    wa_account = db.query(WhatsAppAccount).filter(WhatsAppAccount.pharmacy_id == ctx.pharmacy_id).first()
    pn_id = wa_account.phone_number_id if wa_account and wa_account.is_active else None
    token = (
        decrypt_sensitive_value(wa_account.encrypted_access_token)
        if wa_account and wa_account.encrypted_access_token
        else None
    )

    if payload.message_type == "template" and payload.template_name:
        resp = await whatsapp_client.send_template_message(
            to_phone=customer.phone,
            template_name=payload.template_name,
            phone_number_id=pn_id,
            access_token=token,
        )
    else:
        resp = await whatsapp_client.send_text_message(
            to_phone=customer.phone,
            body=payload.content,
            phone_number_id=pn_id,
            access_token=token,
        )

    enqueue_notification_job(
        {
            "type": "whatsapp_text",
            "to_phone": customer.phone,
            "body": payload.content,
            "phone_number_id": pn_id,
        }
    )
    wamid = (resp.get("messages") or [{}])[0].get("id")
    msg = WhatsAppMessage(
        pharmacy_id=ctx.pharmacy_id,
        conversation_id=conv.id,
        wa_message_id=wamid,
        direction="outbound",
        message_type=payload.message_type,
        content=payload.content,
        delivery_status="sent",
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg


@router.get("/templates")
def list_templates(
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    return db.query(WhatsAppTemplate).filter(WhatsAppTemplate.pharmacy_id == ctx.pharmacy_id).all()


@router.post("/templates", status_code=status.HTTP_201_CREATED)
def create_template(
    payload: TemplateCreate,
    ctx: AuthContext = Depends(require_permissions("whatsapp:manage")),
    db: Session = Depends(get_db),
):
    tpl = WhatsAppTemplate(pharmacy_id=ctx.pharmacy_id, **payload.model_dump())
    db.add(tpl)
    db.commit()
    db.refresh(tpl)
    return tpl
