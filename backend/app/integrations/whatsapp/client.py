from typing import Any, Dict, List, Optional
import httpx

from app.core.config import settings
from app.core.logging import logger
from app.core.security import verify_hmac_sha256_signature


class WhatsAppCloudClient:
    """Meta WhatsApp Business Cloud API client with multi-tenant credential overrides."""

    def verify_webhook_signature(
        self,
        raw_body: bytes,
        signature_header: Optional[str],
        app_secret: Optional[str] = None,
    ) -> bool:
        secret = app_secret or settings.WHATSAPP_APP_SECRET
        if not secret:
            return settings.APP_ENV == "development"
        if not signature_header:
            return False
        return verify_hmac_sha256_signature(
            raw_body,
            signature_header,
            secret,
            prefix="sha256=",
        )

    async def test_connection(
        self,
        *,
        phone_number_id: str,
        access_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        token = access_token or settings.WHATSAPP_ACCESS_TOKEN
        if not token or not phone_number_id:
            return {
                "ok": False,
                "mode": "sandbox_dev",
                "message": "No live Meta Access Token configured; running in local simulation mode.",
            }
        url = f"https://graph.facebook.com/{settings.WHATSAPP_API_VERSION}/{phone_number_id}"
        headers = {"Authorization": f"Bearer {token}"}
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.get(url, headers=headers, params={"fields": "display_phone_number,verified_name,quality_rating"})
            if resp.is_success:
                return {"ok": True, "mode": "live", "details": resp.json()}
            return {"ok": False, "mode": "live", "message": resp.text}

    async def send_text_message(
        self,
        *,
        to_phone: str,
        body: str,
        phone_number_id: Optional[str] = None,
        access_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        pn_id = phone_number_id or settings.WHATSAPP_PHONE_NUMBER_ID
        token = access_token or settings.WHATSAPP_ACCESS_TOKEN
        if not token or not pn_id:
            logger.info("WhatsApp dev-mode outbound text to %s: %s", to_phone, body)
            return {
                "simulated": True,
                "messages": [{"id": f"wamid.dev_{to_phone}_{abs(hash(body)) % 1000000}"}],
            }

        url = f"https://graph.facebook.com/{settings.WHATSAPP_API_VERSION}/{pn_id}/messages"
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to_phone,
            "type": "text",
            "text": {"preview_url": False, "body": body},
        }
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            return resp.json()

    async def send_interactive_buttons(
        self,
        *,
        to_phone: str,
        body_text: str,
        buttons: List[Dict[str, str]],
        phone_number_id: Optional[str] = None,
        access_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        pn_id = phone_number_id or settings.WHATSAPP_PHONE_NUMBER_ID
        token = access_token or settings.WHATSAPP_ACCESS_TOKEN
        if not token or not pn_id:
            logger.info("WhatsApp dev-mode interactive buttons to %s: %s", to_phone, buttons)
            return {
                "simulated": True,
                "messages": [{"id": f"wamid.dev_btn_{to_phone}_{abs(hash(body_text)) % 1000000}"}],
            }

        url = f"https://graph.facebook.com/{settings.WHATSAPP_API_VERSION}/{pn_id}/messages"
        payload = {
            "messaging_product": "whatsapp",
            "to": to_phone,
            "type": "interactive",
            "interactive": {
                "type": "button",
                "body": {"text": body_text},
                "action": {
                    "buttons": [
                        {"type": "reply", "reply": {"id": b["id"], "title": b["title"][:20]}}
                        for b in buttons[:3]
                    ]
                },
            },
        }
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            return resp.json()

    async def send_template_message(
        self,
        *,
        to_phone: str,
        template_name: str,
        language_code: str = "en",
        components: Optional[List[Dict[str, Any]]] = None,
        phone_number_id: Optional[str] = None,
        access_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        pn_id = phone_number_id or settings.WHATSAPP_PHONE_NUMBER_ID
        token = access_token or settings.WHATSAPP_ACCESS_TOKEN
        if not token or not pn_id:
            logger.info("WhatsApp dev-mode template %s to %s", template_name, to_phone)
            return {
                "simulated": True,
                "messages": [{"id": f"wamid.dev_tpl_{to_phone}_{template_name}"}],
            }

        url = f"https://graph.facebook.com/{settings.WHATSAPP_API_VERSION}/{pn_id}/messages"
        payload = {
            "messaging_product": "whatsapp",
            "to": to_phone,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": language_code},
                "components": components or [],
            },
        }
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            return resp.json()


whatsapp_client = WhatsAppCloudClient()
