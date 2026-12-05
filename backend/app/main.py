import asyncio
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy import text

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.logging import logger
from app.core.permissions import AuthContext, require_pharmacy_context
from app.database.base import Base
from app.database.connection import engine
import app.models  # noqa: F401
from app.middleware.rate_limit import RateLimitMiddleware
from app.services.realtime_service import realtime_manager


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info("Starting Village One Smart Pharmacy API (%s)", settings.APP_ENV)
    if settings.APP_ENV == "development":
        try:
            Base.metadata.create_all(bind=engine)
        except Exception as exc:
            logger.warning("Startup table check skipped (database offline?): %s", exc)
    yield
    logger.info("Shutting down Village One Smart Pharmacy API")


app = FastAPI(
    title="Village One – AI Smart Pharmacy API",
    description=(
        "Production-oriented multi-tenant Smart Pharmacy Management, Inventory FEFO, "
        "Pharmacist Verification, WhatsApp Business Cloud API, and LangGraph AI Platform."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RateLimitMiddleware)

app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "healthy", "service": settings.APP_NAME}


@app.get("/health/ready", tags=["Health"])
def readiness_check():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "ready", "database": "connected"}
    except Exception as exc:
        return {"status": "degraded", "database": str(exc)}


@app.websocket("/ws/{pharmacy_id}")
async def websocket_events(websocket: WebSocket, pharmacy_id: str):
    await realtime_manager.connect_ws(pharmacy_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        realtime_manager.disconnect_ws(pharmacy_id, websocket)


@app.get(f"{settings.API_V1_PREFIX}/realtime/events", tags=["Realtime"])
async def sse_events(request: Request, ctx: AuthContext = Depends(require_pharmacy_context)):
    queue = realtime_manager.register_sse(ctx.pharmacy_id)

    async def event_stream():
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=20.0)
                    yield f"data: {msg}\n\n"
                except asyncio.TimeoutError:
                    yield "event: ping\ndata: {}\n\n"
        finally:
            realtime_manager.unregister_sse(ctx.pharmacy_id, queue)

    return StreamingResponse(event_stream(), media_type="text/event-stream")
