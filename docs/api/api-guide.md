# Village One – REST & Realtime API Guide

All REST endpoints are versioned under `/api/v1` and documented live at `/docs` (Swagger UI) and `/openapi.json`.

## Routers

| Prefix | Purpose |
|---|---|
| `/api/v1/auth` | Register, login, refresh JWT, profile |
| `/api/v1/users` | User profile & role listing |
| `/api/v1/pharmacies` | Pharmacy profile & staff onboarding |
| `/api/v1/medicines` | Categories, catalogue CRUD, multi-field search |
| `/api/v1/inventory` | Stock summary, valuation, adjustments, transaction ledger |
| `/api/v1/batches` | Batch stock-in, expiring & expired stock reports |
| `/api/v1/suppliers` | Supplier management |
| `/api/v1/purchases` | Purchase orders, stock receiving, supplier payments |
| `/api/v1/customers` | Customer profiles & delivery addresses |
| `/api/v1/prescriptions` | Prescription upload, OCR extraction, pharmacist-only review |
| `/api/v1/orders` | Order creation, FEFO stock reservation, status workflow |
| `/api/v1/bookings` | Slot management, scheduled bookings, order conversion |
| `/api/v1/billing` | Deterministic estimates, tax invoices, PDF download |
| `/api/v1/payments` | Razorpay/UPI/COD initiation, signature & webhook verification |
| `/api/v1/delivery` | Delivery partners, assignment, dispatch & proof of delivery |
| `/api/v1/whatsapp` | Meta Cloud API webhook verification, inbound/outbound, templates |
| `/api/v1/ai` | LangGraph Master Pharmacy Agent chat & interaction logs |
| `/api/v1/analytics` | Owner dashboard KPIs & 7-day sales trends |
| `/api/v1/admin` | Notifications, audit logs, subscriptions, super-admin pharmacy list |
| `/ws/{pharmacy_id}` | WebSocket live event stream |
| `/api/v1/realtime/events` | Server-Sent Events (SSE) live stream |
