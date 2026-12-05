import hashlib
import hmac
import json
from datetime import date, timedelta

from app.core.config import settings


def _register_owner(client, email: str, pharmacy_name: str):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": "Owner User",
            "phone": f"+9199{abs(hash(email)) % 100000000:08d}",
            "role": "pharmacy_owner",
            "pharmacy_name": pharmacy_name,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_auth_and_tenant_isolation(client):
    owner_a = _register_owner(client, "ownera@v1.in", "Pharmacy Alpha")
    owner_b = _register_owner(client, "ownerb@v1.in", "Pharmacy Beta")

    token_a = owner_a["access_token"]
    pharmacy_b_id = owner_b["user"]["default_pharmacy_id"]

    # Owner A cannot access Pharmacy B using X-Pharmacy-ID
    res = client.get(
        "/api/v1/medicines",
        headers={"Authorization": f"Bearer {token_a}", "X-Pharmacy-ID": pharmacy_b_id},
    )
    assert res.status_code == 403

    # Refresh token works
    refresh = client.post("/api/v1/auth/refresh", json={"refresh_token": owner_a["refresh_token"]})
    assert refresh.status_code == 200
    assert "access_token" in refresh.json()


def test_inventory_fefo_negative_stock_and_purchases(client):
    owner = _register_owner(client, "inv@v1.in", "FEFO Pharmacy")
    headers = {"Authorization": f"Bearer {owner['access_token']}"}

    # Create supplier
    sup_resp = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"name": "Apex Med", "company_name": "Apex Pharma Dist", "phone": "+919800112233"},
    )
    assert sup_resp.status_code == 201
    supplier_id = sup_resp.json()["id"]

    # Create OTC medicine
    med_resp = client.post(
        "/api/v1/medicines",
        headers=headers,
        json={
            "name": "Dolo 650",
            "generic_name": "Paracetamol",
            "strength": "650mg",
            "dosage_form": "Tablet",
            "sku": "DOLO-650",
            "gst_rate": "12.00",
            "prescription_required": False,
            "mrp": "34.00",
            "purchase_price": "22.00",
            "selling_price": "30.00",
        },
    )
    assert med_resp.status_code == 201
    med_id = med_resp.json()["id"]

    # Add two batches: Batch LATE expires later, Batch EARLY expires sooner
    early_exp = (date.today() + timedelta(days=30)).isoformat()
    late_exp = (date.today() + timedelta(days=300)).isoformat()
    expired_exp = (date.today() - timedelta(days=5)).isoformat()

    b_late = client.post(
        "/api/v1/batches",
        headers=headers,
        json={
            "medicine_id": med_id,
            "supplier_id": supplier_id,
            "batch_number": "B-LATE",
            "expiry_date": late_exp,
            "purchase_quantity": 20,
            "purchase_price": "22.00",
            "mrp": "34.00",
            "selling_price": "30.00",
        },
    )
    assert b_late.status_code == 201

    b_early = client.post(
        "/api/v1/batches",
        headers=headers,
        json={
            "medicine_id": med_id,
            "supplier_id": supplier_id,
            "batch_number": "B-EARLY",
            "expiry_date": early_exp,
            "purchase_quantity": 5,
            "purchase_price": "22.00",
            "mrp": "34.00",
            "selling_price": "30.00",
        },
    )
    assert b_early.status_code == 201
    early_batch_id = b_early.json()["id"]

    # Add expired batch - should appear in /expired and NOT in available stock
    b_expired = client.post(
        "/api/v1/batches",
        headers=headers,
        json={
            "medicine_id": med_id,
            "batch_number": "B-OLD",
            "expiry_date": expired_exp,
            "purchase_quantity": 10,
            "purchase_price": "22.00",
            "mrp": "34.00",
            "selling_price": "30.00",
        },
    )
    assert b_expired.status_code == 201
    assert len(client.get("/api/v1/batches/expired", headers=headers).json()) == 1
    assert len(client.get("/api/v1/batches/expiring?within_days=60", headers=headers).json()) == 1

    # Negative stock prevention
    neg = client.post(
        "/api/v1/inventory/adjust",
        headers=headers,
        json={
            "medicine_id": med_id,
            "batch_id": early_batch_id,
            "quantity_delta": -99,
            "transaction_type": "stock_out",
        },
    )
    assert neg.status_code == 400

    # Create customer & order 4 units -> FEFO should reserve from B-EARLY first
    cust = client.post(
        "/api/v1/customers",
        headers=headers,
        json={"full_name": "Asha Devi", "phone": "+919911223344"},
    ).json()

    order = client.post(
        "/api/v1/orders",
        headers=headers,
        json={"customer_id": cust["id"], "items": [{"medicine_id": med_id, "quantity": 4}]},
    )
    assert order.status_code == 201
    order_data = order.json()
    assert order_data["subtotal_amount"] == "120.00"
    assert order_data["tax_amount"] == "14.40"
    assert order_data["total_amount"] == "134.40"

    confirmed = client.post(f"/api/v1/orders/{order_data['id']}/confirm", headers=headers)
    assert confirmed.status_code == 200
    assert confirmed.json()["stock_reserved"] is True
    assert confirmed.json()["items"][0]["batch_id"] == early_batch_id

    # Cancel order -> releases reserved stock back
    cancelled = client.patch(
        f"/api/v1/orders/{order_data['id']}/status",
        headers=headers,
        json={"status": "Cancelled", "comment": "Customer cancelled"},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["stock_reserved"] is False

    # Purchase order receive flow
    po = client.post(
        "/api/v1/purchases",
        headers=headers,
        json={
            "supplier_id": supplier_id,
            "order_date": date.today().isoformat(),
            "items": [
                {
                    "medicine_id": med_id,
                    "batch_number": "B-PO-1",
                    "expiry_date": late_exp,
                    "quantity": 10,
                    "purchase_price": "20.00",
                    "mrp": "34.00",
                    "selling_price": "30.00",
                }
            ],
        },
    )
    assert po.status_code == 201
    rec = client.post(f"/api/v1/purchases/{po.json()['id']}/receive", headers=headers)
    assert rec.status_code == 200
    assert rec.json()["status"] == "received"


def test_prescription_pharmacist_gate_billing_payment_delivery_and_booking(client):
    owner = _register_owner(client, "rxowner@v1.in", "CareRx Pharmacy")
    owner_headers = {"Authorization": f"Bearer {owner['access_token']}"}

    # Add licensed pharmacist staff
    staff_resp = client.post(
        "/api/v1/pharmacies/staff",
        headers=owner_headers,
        json={
            "email": "pharm@v1.in",
            "full_name": "Dr. Priya",
            "password": "Password123!",
            "staff_role": "pharmacist",
            "pharmacist_registration_number": "KSPC-1102",
            "is_licensed_pharmacist": True,
        },
    )
    assert staff_resp.status_code == 201

    pharm_login = client.post(
        "/api/v1/auth/login",
        json={"email": "pharm@v1.in", "password": "Password123!"},
    ).json()
    pharm_headers = {"Authorization": f"Bearer {pharm_login['access_token']}"}

    # Create Schedule H medicine
    med = client.post(
        "/api/v1/medicines",
        headers=owner_headers,
        json={
            "name": "Augmentin 625",
            "generic_name": "Amoxicillin",
            "sku": "AUG-625",
            "prescription_required": True,
            "schedule_classification": "H",
            "mrp": "220.00",
            "purchase_price": "160.00",
            "selling_price": "200.00",
        },
    ).json()
    client.post(
        "/api/v1/batches",
        headers=owner_headers,
        json={
            "medicine_id": med["id"],
            "batch_number": "AUG-01",
            "expiry_date": (date.today() + timedelta(days=180)).isoformat(),
            "purchase_quantity": 30,
            "purchase_price": "160.00",
            "mrp": "220.00",
            "selling_price": "200.00",
        },
    )

    cust = client.post(
        "/api/v1/customers",
        headers=owner_headers,
        json={"full_name": "Rohan Verma", "phone": "+919876543210", "refill_reminder_consent": True},
    ).json()

    # Order Schedule H medicine -> cannot confirm before pharmacist approves prescription
    order = client.post(
        "/api/v1/orders",
        headers=owner_headers,
        json={"customer_id": cust["id"], "items": [{"medicine_id": med["id"], "quantity": 1}]},
    ).json()
    assert order["requires_prescription"] is True
    assert order["status"] == "Awaiting Prescription"

    blocked_confirm = client.post(f"/api/v1/orders/{order['id']}/confirm", headers=owner_headers)
    assert blocked_confirm.status_code == 400

    # Upload prescription
    rx = client.post(
        "/api/v1/prescriptions/upload",
        headers=owner_headers,
        data={"customer_id": cust["id"], "order_id": order["id"], "ocr_hint_text": "Augmentin 625 1 strip"},
        files={"file": ("rx.jpg", b"fake-jpeg-bytes", "image/jpeg")},
    )
    assert rx.status_code == 201
    rx_id = rx.json()["id"]

    # Non-pharmacist owner cannot approve prescription
    forbidden_review = client.post(
        f"/api/v1/prescriptions/{rx_id}/review",
        headers=owner_headers,
        json={"decision": "Approved", "notes": "Trying as owner"},
    )
    assert forbidden_review.status_code == 403

    # Licensed pharmacist approves prescription
    approved_rx = client.post(
        f"/api/v1/prescriptions/{rx_id}/review",
        headers=pharm_headers,
        json={"decision": "Approved", "notes": "Valid Rx verified"},
    )
    assert approved_rx.status_code == 200
    assert approved_rx.json()["status"] == "Approved"

    # Now order confirms and generates final invoice + PDF
    confirmed = client.post(f"/api/v1/orders/{order['id']}/confirm", headers=owner_headers)
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "Confirmed"

    invoices = client.get("/api/v1/billing/invoices", headers=owner_headers).json()
    final_inv = [i for i in invoices if not i["is_estimate"]][0]
    pdf_resp = client.get(f"/api/v1/billing/invoices/{final_inv['id']}/pdf", headers=owner_headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF")

    # Payment initiation + verification
    pay = client.post(
        "/api/v1/payments/initiate",
        headers=owner_headers,
        json={"order_id": order["id"], "payment_method": "upi"},
    ).json()
    ver = client.post(
        "/api/v1/payments/verify",
        headers=owner_headers,
        json={
            "payment_id": pay["id"],
            "provider_order_id": pay["provider_order_id"],
            "provider_payment_id": "pay_dev_12345",
            "provider_signature": "dev_sig_ok",
        },
    )
    assert ver.status_code == 200
    assert ver.json()["status"] == "captured"

    # Delivery partner + assignment + delivery completion
    partner = client.post(
        "/api/v1/delivery/partners",
        headers=owner_headers,
        json={"full_name": "Arjun Rider", "phone": "+919800009999"},
    ).json()
    assign = client.post(
        "/api/v1/delivery/assign",
        headers=owner_headers,
        json={"order_id": order["id"], "partner_id": partner["id"], "delivery_charge": "20.00"},
    ).json()
    delivered = client.patch(
        f"/api/v1/delivery/assignments/{assign['id']}/status",
        headers=owner_headers,
        json={"status": "delivered", "recipient_name": "Rohan Verma"},
    )
    assert delivered.status_code == 200
    assert delivered.json()["status"] == "delivered"

    # Booking slot capacity + duplicate prevention
    slot = client.post(
        "/api/v1/bookings/slots",
        headers=owner_headers,
        json={
            "slot_date": (date.today() + timedelta(days=1)).isoformat(),
            "start_time": "10:00:00",
            "end_time": "12:00:00",
            "slot_type": "delivery",
            "max_capacity": 1,
        },
    ).json()
    bk = client.post(
        "/api/v1/bookings",
        headers=owner_headers,
        json={
            "customer_id": cust["id"],
            "slot_id": slot["id"],
            "scheduled_date": (date.today() + timedelta(days=1)).isoformat(),
            "time_slot_label": "10:00 - 12:00",
            "items": [{"medicine_id": med["id"], "medicine_name": "Augmentin 625", "quantity": 1}],
        },
    )
    assert bk.status_code == 201
    dup_bk = client.post(
        "/api/v1/bookings",
        headers=owner_headers,
        json={
            "customer_id": cust["id"],
            "slot_id": slot["id"],
            "scheduled_date": (date.today() + timedelta(days=1)).isoformat(),
            "time_slot_label": "10:00 - 12:00",
            "items": [{"medicine_id": med["id"], "medicine_name": "Augmentin 625", "quantity": 1}],
        },
    )
    assert dup_bk.status_code == 409


def test_whatsapp_webhook_dedup_and_ai_assistant(client):
    owner = _register_owner(client, "wa@v1.in", "WhatsApp Smart Pharmacy")
    headers = {"Authorization": f"Bearer {owner['access_token']}"}

    med = client.post(
        "/api/v1/medicines",
        headers=headers,
        json={
            "name": "Dolo 650 Tablet",
            "generic_name": "Paracetamol",
            "strength": "650mg",
            "dosage_form": "Tablet",
            "sku": "DOLO-WA",
            "prescription_required": False,
            "mrp": "34.00",
            "purchase_price": "20.00",
            "selling_price": "30.00",
        },
    ).json()
    client.post(
        "/api/v1/batches",
        headers=headers,
        json={
            "medicine_id": med["id"],
            "batch_number": "WA-01",
            "expiry_date": (date.today() + timedelta(days=100)).isoformat(),
            "purchase_quantity": 50,
            "purchase_price": "20.00",
            "mrp": "34.00",
            "selling_price": "30.00",
        },
    )

    # Webhook verification
    verify = client.get(
        "/api/v1/whatsapp/webhook",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": settings.WHATSAPP_VERIFY_TOKEN,
            "hub.challenge": "123456",
        },
    )
    assert verify.status_code == 200
    assert verify.text == "123456"

    # Incoming WhatsApp message
    wa_payload = {
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "contacts": [{"profile": {"name": "Sita"}}],
                            "messages": [
                                {
                                    "id": "wamid.unique_1",
                                    "from": "919876500001",
                                    "type": "text",
                                    "text": {"body": "I need 2 Dolo 650"},
                                }
                            ],
                        }
                    }
                ]
            }
        ]
    }
    raw = json.dumps(wa_payload).encode("utf-8")
    sig_hdr = {}
    if settings.WHATSAPP_APP_SECRET:
        sig = hmac.new(settings.WHATSAPP_APP_SECRET.encode("utf-8"), raw, hashlib.sha256).hexdigest()
        sig_hdr = {"X-Hub-Signature-256": f"sha256={sig}"}

    first = client.post("/api/v1/whatsapp/webhook", content=raw, headers=sig_hdr)
    assert first.status_code == 200
    assert first.json()["processed_messages"] == 1

    # Duplicate webhook delivery is deduplicated
    second = client.post("/api/v1/whatsapp/webhook", content=raw, headers=sig_hdr)
    assert second.status_code == 200
    assert second.json()["processed_messages"] == 0

    # AI Assistant endpoint
    ai_resp = client.post(
        "/api/v1/ai/assistant/chat",
        headers=headers,
        json={"message": "Order 2 Dolo 650"},
    )
    assert ai_resp.status_code == 200
    ai_data = ai_resp.json()
    assert ai_data["matched_medicines"][0]["name"] == "Dolo 650 Tablet"
    assert ai_data["estimated_bill"]["total_amount"] > 0

    # Analytics overview
    overview = client.get("/api/v1/analytics/overview", headers=headers)
    assert overview.status_code == 200
    assert overview.json()["total_inventory_valuation"] == 1000.0


def test_owner_whatsapp_and_payment_gateway_connections(client):
    owner = _register_owner(client, "connect@v1.in", "Connect Pharmacy")
    headers = {"Authorization": f"Bearer {owner['access_token']}"}

    # Connect owner WhatsApp Business account
    wa_save = client.put(
        "/api/v1/whatsapp/account",
        headers=headers,
        json={
            "display_phone_number": "+91 98450 99887",
            "phone_number_id": "109876543210",
            "business_account_id": "209876543210",
            "access_token": "EAAG_SECRET_TOKEN_XYZ",
            "app_secret": "APP_SECRET_XYZ",
            "verify_token": "custom_verify_tok",
            "is_active": True,
        },
    )
    assert wa_save.status_code == 200
    wa_data = wa_save.json()
    assert wa_data["connected"] is True
    assert wa_data["has_access_token"] is True
    assert "EAAG_SECRET_TOKEN_XYZ" not in json.dumps(wa_data)
    assert "APP_SECRET_XYZ" not in json.dumps(wa_data)

    # Custom verify_token works on Meta webhook challenge
    challenge = client.get(
        "/api/v1/whatsapp/webhook",
        params={"hub.mode": "subscribe", "hub.verify_token": "custom_verify_tok", "hub.challenge": "ok99"},
    )
    assert challenge.status_code == 200
    assert challenge.text == "ok99"

    # Connect owner Payment Gateway (Razorpay + UPI VPA)
    gw_save = client.put(
        "/api/v1/payments/gateway",
        headers=headers,
        json={
            "provider": "upi_direct",
            "mode": "live",
            "upi_vpa": "connectpharmacy@okicici",
            "cod_enabled": True,
            "is_active": True,
        },
    )
    assert gw_save.status_code == 200
    gw_data = gw_save.json()
    assert gw_data["connected"] is True
    assert gw_data["upi_vpa"] == "connectpharmacy@okicici"
