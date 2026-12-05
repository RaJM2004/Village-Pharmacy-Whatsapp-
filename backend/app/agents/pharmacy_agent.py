import json
import re
from datetime import date
from decimal import Decimal
from typing import Any, Dict, List, Optional, TypedDict
from uuid import UUID

from langgraph.graph import END, StateGraph
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import logger
from app.models.ai import AIInteraction
from app.models.medicine import Medicine, MedicineBatch
from app.models.order import Order
from app.models.pharmacy import Pharmacy
from app.schemas.order import OrderItemInput
from app.services.billing_service import calculate_order_totals


class PharmacyAgentState(TypedDict, total=False):
    pharmacy_id: UUID
    customer_id: Optional[UUID]
    conversation_id: Optional[UUID]
    message: str
    language: str
    intent: str
    extracted_items: List[Dict[str, Any]]
    matched_medicines: List[Dict[str, Any]]
    inventory_results: List[Dict[str, Any]]
    estimated_bill: Optional[Dict[str, Any]]
    requires_prescription: bool
    requires_pharmacist_review: bool
    safety_notice: Optional[str]
    reply_text: str


SAFETY_NOTICE_TEXT = (
    "Pharmacist verification is mandatory for prescription medicines. "
    "AI cannot diagnose, recommend treatment, approve prescriptions, or substitute medicines."
)


def _llm_extract_medicines(message: str, language: str = "en") -> Optional[Dict[str, Any]]:
    """Optional structured extraction using Gemini or OpenAI when API keys are configured."""
    prompt = (
        "You are a pharmacy order extraction parser. Extract intent and requested medicines ONLY. "
        "Never diagnose, recommend treatment, or invent prices. Return strict JSON with keys: "
        '{"intent": "order|booking|status|support", "items": [{"name": str, "strength": str|null, "quantity": int, "dosage_form": str|null}]}. '
        f"Language: {language}. Customer message: {message}"
    )

    if settings.GEMINI_API_KEY:
        try:
            from google import genai  # type: ignore

            client = genai.Client(api_key=settings.GEMINI_API_KEY)
            resp = client.models.generate_content(
                model="gemini-2.0-flash",
                contents=prompt,
                config={"response_mime_type": "application/json"},
            )
            return json.loads(resp.text)
        except Exception as exc:
            logger.warning("Gemini extraction fallback triggered: %s", exc)

    if settings.OPENAI_API_KEY:
        try:
            from openai import OpenAI  # type: ignore

            client = OpenAI(api_key=settings.OPENAI_API_KEY)
            resp = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
            )
            return json.loads(resp.choices[0].message.content or "{}")
        except Exception as exc:
            logger.warning("OpenAI extraction fallback triggered: %s", exc)

    return None


def _heuristic_extract(message: str) -> Dict[str, Any]:
    lower = message.lower()
    if any(k in lower for k in ("status", "where is my order", "track", "delivery status")):
        return {"intent": "status", "items": []}
    if any(k in lower for k in ("timing", "open", "hours", "address", "help")):
        return {"intent": "support", "items": []}
    if any(k in lower for k in ("book", "schedule", "slot", "pickup tomorrow", "refill")):
        intent = "booking"
    else:
        intent = "order"

    # Parse segments separated by comma, newline, or "and"
    segments = re.split(r"[,;\n]+|\band\b", message, flags=re.IGNORECASE)
    items: List[Dict[str, Any]] = []
    for seg in segments:
        cleaned = seg.strip()
        if not cleaned:
            continue
        # Remove common polite prefixes
        cleaned = re.sub(
            r"^(i need|please send|order|send me|want|need|give me|book|get me)\s+",
            "",
            cleaned,
            flags=re.IGNORECASE,
        ).strip()
        if not cleaned or len(cleaned) < 2:
            continue

        qty = 1
        qty_match = re.search(r"\b(\d+)\s*(?:strips?|tablets?|tabs?|capsules?|caps?|bottles?|packs?|pcs?|x)?\b", cleaned, re.IGNORECASE)
        strength_match = re.search(r"\b(\d+\s*(?:mg|mcg|g|ml|iu))\b", cleaned, re.IGNORECASE)

        if qty_match:
            candidate = int(qty_match.group(1))
            if not strength_match or qty_match.start() != strength_match.start():
                if 0 < candidate <= 500:
                    qty = candidate

        strength = strength_match.group(1).replace(" ", "") if strength_match else None
        dosage_form = None
        for form in ("tablet", "capsule", "syrup", "injection", "ointment", "cream", "drops", "inhaler"):
            if form in cleaned.lower():
                dosage_form = form
                break

        name_base = cleaned
        if qty_match and (not strength_match or qty_match.start() != strength_match.start()):
            name_base = (cleaned[:qty_match.start()] + cleaned[qty_match.end():]).strip()
        name_part = re.sub(r"\b\d+\s*(?:mg|mcg|g|ml|iu)\b", "", name_base, flags=re.IGNORECASE)
        name_part = re.sub(r"\b(?:tablets?|capsules?|syrup|strips?|please)\b", "", name_part, flags=re.IGNORECASE).strip(" -:")
        if name_part:
            items.append(
                {
                    "name": name_part,
                    "strength": strength,
                    "quantity": qty,
                    "dosage_form": dosage_form,
                }
            )
    return {"intent": intent, "items": items}


def run_pharmacy_agent(
    db: Session,
    *,
    pharmacy_id: UUID,
    message: str,
    customer_id: Optional[UUID] = None,
    conversation_id: Optional[UUID] = None,
    language: str = "en",
) -> PharmacyAgentState:
    """LangGraph-orchestrated Master Pharmacy Agent with deterministic catalogue & billing."""

    def order_understanding_node(state: PharmacyAgentState) -> PharmacyAgentState:
        parsed = _llm_extract_medicines(state["message"], state.get("language", "en"))
        if not parsed or not parsed.get("intent"):
            parsed = _heuristic_extract(state["message"])
        return {
            **state,
            "intent": parsed.get("intent", "order"),
            "extracted_items": parsed.get("items", []),
        }

    def medicine_discovery_node(state: PharmacyAgentState) -> PharmacyAgentState:
        if state.get("intent") in ("status", "support"):
            return {**state, "matched_medicines": []}

        matched: List[Dict[str, Any]] = []
        for req_item in state.get("extracted_items", []):
            term = req_item["name"].strip()
            if not term:
                continue
            pattern = f"%{term}%"
            candidates = (
                db.query(Medicine)
                .filter(
                    Medicine.pharmacy_id == state["pharmacy_id"],
                    Medicine.is_active.is_(True),
                    or_(
                        Medicine.name.ilike(pattern),
                        Medicine.generic_name.ilike(pattern),
                        Medicine.brand_name.ilike(pattern),
                        Medicine.composition.ilike(pattern),
                    ),
                )
                .limit(5)
                .all()
            )
            exact = None
            for cand in candidates:
                if not req_item.get("strength") or (
                    cand.strength and req_item["strength"].lower() in cand.strength.lower()
                ):
                    exact = cand
                    break
            chosen = exact or (candidates[0] if candidates else None)
            if chosen:
                matched.append(
                    {
                        "requested_name": req_item["name"],
                        "medicine_id": str(chosen.id),
                        "name": chosen.name,
                        "generic_name": chosen.generic_name,
                        "strength": chosen.strength,
                        "dosage_form": chosen.dosage_form,
                        "quantity": int(req_item.get("quantity") or 1),
                        "prescription_required": chosen.prescription_required
                        or chosen.schedule_classification in ("H", "H1", "X"),
                        "schedule_classification": chosen.schedule_classification,
                        "unit_price": float(chosen.selling_price),
                        "alternatives_note": "No auto-substitution applied",
                    }
                )
        return {**state, "matched_medicines": matched}

    def inventory_check_node(state: PharmacyAgentState) -> PharmacyAgentState:
        today = date.today()
        inv_results: List[Dict[str, Any]] = []
        for item in state.get("matched_medicines", []):
            med_id = UUID(item["medicine_id"])
            batches = (
                db.query(MedicineBatch)
                .filter(
                    MedicineBatch.pharmacy_id == state["pharmacy_id"],
                    MedicineBatch.medicine_id == med_id,
                    MedicineBatch.is_active.is_(True),
                    MedicineBatch.expiry_date >= today,
                    MedicineBatch.available_quantity > 0,
                )
                .order_by(MedicineBatch.expiry_date.asc())
                .all()
            )
            total_avail = sum(b.available_quantity for b in batches)
            inv_results.append(
                {
                    **item,
                    "available_quantity": total_avail,
                    "in_stock": total_avail >= item["quantity"],
                    "earliest_expiry": batches[0].expiry_date.isoformat() if batches else None,
                }
            )
        return {**state, "inventory_results": inv_results, "matched_medicines": inv_results}

    def billing_estimate_node(state: PharmacyAgentState) -> PharmacyAgentState:
        in_stock_items = [m for m in state.get("matched_medicines", []) if m.get("in_stock")]
        if not in_stock_items:
            return {**state, "estimated_bill": None}

        order_inputs = [
            OrderItemInput(medicine_id=UUID(m["medicine_id"]), quantity=int(m["quantity"]))
            for m in in_stock_items
        ]
        calc_items, totals, req_rx = calculate_order_totals(
            db,
            pharmacy_id=state["pharmacy_id"],
            items_input=order_inputs,
        )
        bill_dict = {
            "subtotal_amount": float(totals["subtotal_amount"]),
            "discount_amount": float(totals["discount_amount"]),
            "tax_amount": float(totals["tax_amount"]),
            "delivery_charge": float(totals["delivery_charge"]),
            "total_amount": float(totals["total_amount"]),
            "currency": "INR",
            "line_items": [
                {
                    "medicine_name": ci["medicine"].name,
                    "quantity": ci["quantity"],
                    "unit_price": float(ci["unit_price"]),
                    "gst_rate": float(ci["gst_rate"]),
                    "gst_amount": float(ci["gst_amount"]),
                    "line_total": float(ci["line_total"]),
                }
                for ci in calc_items
            ],
        }
        return {
            **state,
            "estimated_bill": bill_dict,
            "requires_prescription": req_rx,
            "requires_pharmacist_review": req_rx,
        }

    def response_builder_node(state: PharmacyAgentState) -> PharmacyAgentState:
        intent = state.get("intent", "order")
        pharmacy = db.get(Pharmacy, state["pharmacy_id"])
        pharmacy_name = pharmacy.name if pharmacy else "Village One Pharmacy"

        if intent == "status" and state.get("customer_id"):
            latest_order = (
                db.query(Order)
                .filter(
                    Order.pharmacy_id == state["pharmacy_id"],
                    Order.customer_id == state["customer_id"],
                )
                .order_by(Order.created_at.desc())
                .first()
            )
            if latest_order:
                reply = (
                    f"Your latest order #{latest_order.order_number} is currently '{latest_order.status}'. "
                    f"Total amount: INR {latest_order.total_amount:.2f}."
                )
            else:
                reply = f"No recent orders found for your account at {pharmacy_name}."
            return {**state, "reply_text": reply, "safety_notice": SAFETY_NOTICE_TEXT}

        if intent == "support":
            hours = pharmacy.operating_hours if pharmacy and pharmacy.operating_hours else "9:00 AM - 9:30 PM"
            addr = f"{pharmacy.address_line1}, {pharmacy.city}" if pharmacy else "Local Pharmacy"
            reply = (
                f"Welcome to {pharmacy_name} ({addr}). Operating hours: {hours}. "
                "Send a medicine name or upload a clear prescription image to begin an order."
            )
            return {**state, "reply_text": reply, "safety_notice": SAFETY_NOTICE_TEXT}

        matches = state.get("matched_medicines", [])
        if not matches:
            reply = (
                "I could not match those items in our verified pharmacy catalogue. "
                "Please share the exact medicine name or upload a prescription image for our pharmacist to review."
            )
            return {
                **state,
                "reply_text": reply,
                "requires_pharmacist_review": True,
                "safety_notice": SAFETY_NOTICE_TEXT,
            }

        lines = [f"Catalogue check for {pharmacy_name}:"]
        for m in matches:
            stock_label = "In Stock" if m["in_stock"] else f"Only {m['available_quantity']} available"
            rx_label = " [Prescription Required]" if m["prescription_required"] else ""
            lines.append(f"- {m['name']} x {m['quantity']} ({stock_label}){rx_label}")

        if state.get("estimated_bill"):
            bill = state["estimated_bill"]
            lines.append(f"Estimated Total (incl. GST): INR {bill['total_amount']:.2f}")

        if state.get("requires_prescription"):
            lines.append(
                "One or more items require a valid prescription. Please upload your prescription image for licensed pharmacist verification before confirmation."
            )
        else:
            lines.append("Reply CONFIRM to place this order, or let us know if you prefer pickup or home delivery.")

        return {
            **state,
            "reply_text": "\n".join(lines),
            "safety_notice": SAFETY_NOTICE_TEXT,
        }

    graph = StateGraph(PharmacyAgentState)
    graph.add_node("order_understanding", order_understanding_node)
    graph.add_node("medicine_discovery", medicine_discovery_node)
    graph.add_node("inventory_check", inventory_check_node)
    graph.add_node("billing_estimate", billing_estimate_node)
    graph.add_node("response_builder", response_builder_node)

    graph.set_entry_point("order_understanding")
    graph.add_edge("order_understanding", "medicine_discovery")
    graph.add_edge("medicine_discovery", "inventory_check")
    graph.add_edge("inventory_check", "billing_estimate")
    graph.add_edge("billing_estimate", "response_builder")
    graph.add_edge("response_builder", END)

    app_graph = graph.compile()
    result: PharmacyAgentState = app_graph.invoke(
        {
            "pharmacy_id": pharmacy_id,
            "customer_id": customer_id,
            "conversation_id": conversation_id,
            "message": message,
            "language": language,
            "requires_prescription": False,
            "requires_pharmacist_review": False,
        }
    )

    db.add(
        AIInteraction(
            pharmacy_id=pharmacy_id,
            customer_id=customer_id,
            conversation_id=conversation_id,
            agent_name="master_pharmacy_agent",
            user_input=message,
            structured_output={
                "intent": result.get("intent"),
                "extracted_items": result.get("extracted_items", []),
                "matched_medicines": result.get("matched_medicines", []),
                "estimated_bill": result.get("estimated_bill"),
            },
            response_text=result.get("reply_text"),
            requires_pharmacist_review=bool(result.get("requires_pharmacist_review")),
        )
    )
    db.flush()
    return result


def extract_prescription_ocr_data(
    db: Session,
    *,
    pharmacy_id: UUID,
    ocr_hint_text: Optional[str] = None,
    file_bytes: Optional[bytes] = None,
    mime_type: str = "image/jpeg",
) -> Dict[str, Any]:
    """Prescription OCR Agent: extracts structured medicine lines and ALWAYS flags for pharmacist review."""
    extracted_raw = ocr_hint_text or ""
    structured_items: List[Dict[str, Any]] = []

    if file_bytes and settings.GEMINI_API_KEY:
        try:
            from google import genai  # type: ignore
            from google.genai import types  # type: ignore

            client = genai.Client(api_key=settings.GEMINI_API_KEY)
            prompt = (
                "Extract readable prescription lines as strict JSON: "
                '{"raw_text": str, "doctor_name": str|null, "items": [{"name": str, "strength": str|null, "dosage": str|null, "quantity": int|null, "confidence": float}]}. '
                "Mark low confidence (<0.75) for handwritten or ambiguous text."
            )
            resp = client.models.generate_content(
                model="gemini-2.0-flash",
                contents=[types.Part.from_bytes(data=file_bytes, mime_type=mime_type), prompt],
                config={"response_mime_type": "application/json"},
            )
            parsed = json.loads(resp.text)
            extracted_raw = parsed.get("raw_text", extracted_raw)
            structured_items = parsed.get("items", [])
        except Exception as exc:
            logger.warning("Vision OCR fallback triggered: %s", exc)

    if not structured_items and extracted_raw:
        parsed_heuristic = _heuristic_extract(extracted_raw)
        for item in parsed_heuristic.get("items", []):
            structured_items.append(
                {
                    "name": item["name"],
                    "strength": item.get("strength"),
                    "dosage": "As directed by physician",
                    "quantity": item.get("quantity") or 1,
                    "confidence": 0.72,
                }
            )

    if not structured_items:
        structured_items.append(
            {
                "name": "Unreadable / Manual Pharmacist Inspection Required",
                "strength": None,
                "dosage": None,
                "quantity": 1,
                "confidence": 0.25,
            }
        )

    enriched: List[Dict[str, Any]] = []
    for item in structured_items:
        med = (
            db.query(Medicine)
            .filter(
                Medicine.pharmacy_id == pharmacy_id,
                Medicine.is_active.is_(True),
                or_(
                    Medicine.name.ilike(f"%{item['name']}%"),
                    Medicine.generic_name.ilike(f"%{item['name']}%"),
                ),
            )
            .first()
        )
        conf = float(item.get("confidence") or 0.5)
        enriched.append(
            {
                "extracted_name": item["name"],
                "extracted_strength": item.get("strength"),
                "extracted_dosage": item.get("dosage"),
                "extracted_quantity": item.get("quantity") or 1,
                "matched_medicine_id": med.id if med else None,
                "confidence_score": conf,
                "is_uncertain": conf < 0.85 or med is None,
            }
        )

    return {
        "raw_text": extracted_raw or "Uploaded prescription image queued for pharmacist review",
        "items": enriched,
    }
