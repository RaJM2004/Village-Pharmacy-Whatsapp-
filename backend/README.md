# Village One – FastAPI Backend

Independent Python + FastAPI + SQLAlchemy 2.0 + PostgreSQL + Redis + LangGraph backend for the **Village One** Smart Pharmacy platform.

## Setup

```bash
cp .env.example .env
pip install -r requirements.txt
alembic upgrade head
python -m scripts.seed_demo
uvicorn app.main:app --reload --port 8000
```

## API Documentation

- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- OpenAPI JSON: `http://localhost:8000/openapi.json`

## Testing

```bash
pytest -v
```
