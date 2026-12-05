from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.agents.pharmacy_agent import run_pharmacy_agent
from app.core.permissions import AuthContext, require_permissions, require_pharmacy_context
from app.database.session import get_db
from app.models.ai import AIInteraction
from app.schemas.operations import AIChatRequest, AIChatResponse

router = APIRouter(prefix="/ai", tags=["AI Pharmacy Assistant"])


@router.post("/assistant/chat", response_model=AIChatResponse)
def chat_with_assistant(
    payload: AIChatRequest,
    ctx: AuthContext = Depends(require_permissions("ai:use")),
    db: Session = Depends(get_db),
):
    state = run_pharmacy_agent(
        db,
        pharmacy_id=ctx.pharmacy_id,
        message=payload.message,
        customer_id=payload.customer_id,
        conversation_id=payload.conversation_id,
        language=payload.language,
    )
    db.commit()
    return AIChatResponse(
        intent=state.get("intent", "order"),
        reply_text=state.get("reply_text", ""),
        extracted_items=state.get("extracted_items", []),
        matched_medicines=state.get("matched_medicines", []),
        estimated_bill=state.get("estimated_bill"),
        requires_prescription=bool(state.get("requires_prescription")),
        requires_pharmacist_review=bool(state.get("requires_pharmacist_review")),
        safety_notice=state.get("safety_notice"),
    )


@router.get("/interactions")
def list_ai_interactions(
    limit: int = 50,
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    return (
        db.query(AIInteraction)
        .filter(AIInteraction.pharmacy_id == ctx.pharmacy_id)
        .order_by(AIInteraction.created_at.desc())
        .limit(limit)
        .all()
    )
