from fastapi import APIRouter

from app.api.v1.admin.router import router as admin_router
from app.api.v1.ai.router import router as ai_router
from app.api.v1.analytics.router import router as analytics_router
from app.api.v1.auth.router import router as auth_router
from app.api.v1.batches.router import router as batches_router
from app.api.v1.billing.router import router as billing_router
from app.api.v1.bookings.router import router as bookings_router
from app.api.v1.customers.router import router as customers_router
from app.api.v1.delivery.router import router as delivery_router
from app.api.v1.inventory.router import router as inventory_router
from app.api.v1.medicines.router import router as medicines_router
from app.api.v1.orders.router import router as orders_router
from app.api.v1.payments.router import router as payments_router
from app.api.v1.pharmacies.router import router as pharmacies_router
from app.api.v1.prescriptions.router import router as prescriptions_router
from app.api.v1.purchases.router import router as purchases_router
from app.api.v1.suppliers.router import router as suppliers_router
from app.api.v1.users.router import router as users_router
from app.api.v1.whatsapp.router import router as whatsapp_router

api_router = APIRouter()

api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(pharmacies_router)
api_router.include_router(medicines_router)
api_router.include_router(inventory_router)
api_router.include_router(batches_router)
api_router.include_router(suppliers_router)
api_router.include_router(purchases_router)
api_router.include_router(customers_router)
api_router.include_router(prescriptions_router)
api_router.include_router(orders_router)
api_router.include_router(bookings_router)
api_router.include_router(billing_router)
api_router.include_router(payments_router)
api_router.include_router(delivery_router)
api_router.include_router(whatsapp_router)
api_router.include_router(ai_router)
api_router.include_router(analytics_router)
api_router.include_router(admin_router)
