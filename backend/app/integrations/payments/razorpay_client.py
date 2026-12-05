import hashlib
import hmac
from decimal import Decimal
from typing import Any, Dict, Optional
from uuid import uuid4

import httpx

from app.core.config import settings
from app.core.security import verify_hmac_sha256_signature


class RazorpayPaymentClient:
    """Razorpay / UPI payment gateway integration supporting per-pharmacy credentials."""

    def create_order_and_link(
        self,
        *,
        amount_inr: Decimal,
        receipt: str,
        customer_name: str,
        customer_phone: str,
        key_id: Optional[str] = None,
        key_secret: Optional[str] = None,
        upi_vpa: Optional[str] = None,
        provider: str = "razorpay",
    ) -> Dict[str, Any]:
        amount_paise = int(amount_inr * 100)
        resolved_key_id = key_id or settings.RAZORPAY_KEY_ID
        resolved_key_secret = key_secret or settings.RAZORPAY_KEY_SECRET

        if provider == "upi_direct" and upi_vpa:
            upi_uri = (
                f"upi://pay?pa={upi_vpa}&pn=VillageOnePharmacy&tr={receipt}&am={amount_inr:.2f}&cu=INR"
            )
            return {
                "provider_order_id": f"upi_{receipt}",
                "payment_link_url": upi_uri,
                "amount_paise": amount_paise,
                "currency": "INR",
                "simulated": False,
            }

        if not resolved_key_id or not resolved_key_secret:
            order_id = f"order_dev_{uuid4().hex[:14]}"
            return {
                "provider_order_id": order_id,
                "payment_link_url": f"https://rzp.io/i/dev_{order_id}",
                "amount_paise": amount_paise,
                "currency": "INR",
                "simulated": True,
            }

        auth = (resolved_key_id, resolved_key_secret)
        with httpx.Client(timeout=15.0) as client:
            order_resp = client.post(
                "https://api.razorpay.com/v1/orders",
                auth=auth,
                json={"amount": amount_paise, "currency": "INR", "receipt": receipt},
            )
            order_resp.raise_for_status()
            order_data = order_resp.json()

            link_resp = client.post(
                "https://api.razorpay.com/v1/payment_links",
                auth=auth,
                json={
                    "amount": amount_paise,
                    "currency": "INR",
                    "description": f"Village One Pharmacy Order {receipt}",
                    "customer": {"name": customer_name, "contact": customer_phone},
                },
            )
            link_url = link_resp.json().get("short_url") if link_resp.is_success else None
            return {
                "provider_order_id": order_data["id"],
                "payment_link_url": link_url,
                "amount_paise": amount_paise,
                "currency": "INR",
                "simulated": False,
            }

    def verify_payment_signature(
        self,
        *,
        provider_order_id: str,
        provider_payment_id: str,
        provider_signature: str,
        key_secret: Optional[str] = None,
    ) -> bool:
        secret = key_secret or settings.RAZORPAY_KEY_SECRET
        if not secret:
            return settings.APP_ENV == "development" and provider_signature.startswith("dev_sig_")
        msg = f"{provider_order_id}|{provider_payment_id}".encode("utf-8")
        expected = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, provider_signature)

    def verify_webhook_signature(
        self,
        raw_body: bytes,
        signature: Optional[str],
        webhook_secret: Optional[str] = None,
    ) -> bool:
        secret = webhook_secret or settings.RAZORPAY_WEBHOOK_SECRET or settings.RAZORPAY_KEY_SECRET
        if not secret:
            return settings.APP_ENV == "development"
        if not signature:
            return False
        return verify_hmac_sha256_signature(raw_body, signature, secret)


razorpay_client = RazorpayPaymentClient()
