# Village One – AI Smart Pharmacy

An intelligent, production-oriented Smart Pharmacy Management and WhatsApp Ordering Platform built with a strictly separated **React + TypeScript** frontend and **FastAPI + PostgreSQL** backend.

> "An intelligent pharmacy platform that connects customers to their local pharmacy through WhatsApp, enabling medicine requests, prescription verification, transparent billing, inventory management and home delivery."

## Architecture Overview

- `frontend/`: Independent React 18 + TypeScript + Vite + Tailwind CSS SaaS dashboard. Communicates exclusively with the backend via REST (`/api/v1`) and WebSockets (`/ws`).
- `backend/`: Independent FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL + Redis + LangGraph AI backend.
- `infrastructure/`: Dockerfiles, Nginx reverse-proxy, Kubernetes deployment manifests, and Prometheus monitoring configuration.
- `docs/`: Architecture diagrams, PostgreSQL ER diagram & schema notes, API guide, and workflow specifications.

## Quick Start (Docker Compose)

1. Copy environment templates:
   - `cp backend/.env.example backend/.env`
   - `cp frontend/.env.example frontend/.env`
2. Start services:
   - `docker compose up --build`
3. Access:
   - Frontend Dashboard: `http://localhost:5173`
   - Backend API Docs (Swagger): `http://localhost:8000/docs`

## Local Development

### Backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -r requirements.txt
alembic upgrade head
python -m scripts.seed_demo
uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

## Regulatory & Safety Guardrails

- **No Autonomous Dispensing**: AI agents never approve prescriptions, diagnose patients, recommend treatment, authorize substitutions, or charge customers.
- **Pharmacist Oversight**: Prescription-required (Schedule H/H1/X) medicines strictly require licensed pharmacist approval before dispensing or payment capture.
- **Deterministic Billing**: All prices, discounts, GST, and delivery charges are computed deterministically from verified PostgreSQL catalogue and batch records—never by an LLM.
- **Atomic FEFO Inventory**: Batch allocation uses First-Expiry-First-Out with row-level locking (`SELECT ... FOR UPDATE`), atomic stock reservation, and zero negative stock guarantees.
