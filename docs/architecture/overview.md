# Village One – System Architecture

## Strict Separation of Concerns

- **Frontend (`frontend/`)**: Independent React 18 + TypeScript + Vite + Tailwind CSS SPA. Never accesses PostgreSQL directly; communicates exclusively via REST (`/api/v1/*`) and WebSockets (`/ws/{pharmacy_id}`).
- **Backend (`backend/`)**: Independent FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL + Redis + LangGraph service.
- **Multi-Tenant Isolation**: Every pharmacy entity is scoped by `pharmacy_id`. `AuthContext` validates `X-Pharmacy-ID` against the authenticated user's roles, staff memberships, or ownership.

```mermaid
flowchart LR
    C[Customer via WhatsApp] --> WA[Meta WhatsApp Cloud API]
    WA -->|Webhook + HMAC| BE[FastAPI Backend]
    FE[React Dashboard] -->|REST /api/v1 & WS| BE
    BE --> LG[LangGraph Pharmacy Agent]
    LG --> PG[(PostgreSQL + pgvector)]
    BE --> PG
    BE --> RD[(Redis Cache & Worker Queue)]
    BE --> ST[(Prescription Storage)]
    BE --> RP[Razorpay Gateway]
```
