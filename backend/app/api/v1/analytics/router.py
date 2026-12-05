from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.permissions import AuthContext, require_pharmacy_context
from app.database.session import get_db
from app.models.billing import Payment
from app.models.delivery import DeliveryAssignment
from app.models.inventory import Inventory
from app.models.medicine import Medicine, MedicineBatch
from app.models.order import Order

router = APIRouter(prefix="/analytics", tags=["Analytics & Dashboard"])


@router.get("/overview")
def get_dashboard_overview(
    ctx: AuthContext = Depends(require_pharmacy_context),
    db: Session = Depends(get_db),
):
    today_date = date.today()
    today_start = datetime.combine(today_date, datetime.min.time(), tzinfo=timezone.utc)

    orders = db.query(Order).filter(Order.pharmacy_id == ctx.pharmacy_id).all()
    total_orders = len(orders)
    pending_orders = sum(1 for o in orders if o.status in ("Pending", "Awaiting Prescription", "Awaiting Customer Confirmation", "Confirmed", "Packing"))
    awaiting_pharmacist = sum(1 for o in orders if o.status in ("Awaiting Prescription", "Under Pharmacist Review"))
    completed_orders = sum(1 for o in orders if o.status in ("Delivered", "Completed"))

    today_sales = Decimal("0.00")
    total_revenue = Decimal("0.00")
    for o in orders:
        if o.status not in ("Cancelled", "Refunded"):
            total_revenue += o.total_amount
            created = o.created_at
            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
            if created >= today_start:
                today_sales += o.total_amount

    pending_deliveries = (
        db.query(DeliveryAssignment)
        .filter(
            DeliveryAssignment.pharmacy_id == ctx.pharmacy_id,
            DeliveryAssignment.status.in_(["assigned", "picked_up", "dispatched", "out_for_delivery"]),
        )
        .count()
    )

    inventories = db.query(Inventory).filter(Inventory.pharmacy_id == ctx.pharmacy_id).all()
    total_valuation = sum((inv.valuation_amount for inv in inventories), Decimal("0.00"))
    low_stock_count = 0
    for inv in inventories:
        med = db.get(Medicine, inv.medicine_id)
        if med and med.is_active and inv.total_available <= med.min_stock_level:
            low_stock_count += 1

    expiring_cutoff = today_date + timedelta(days=60)
    expiring_count = (
        db.query(MedicineBatch)
        .filter(
            MedicineBatch.pharmacy_id == ctx.pharmacy_id,
            MedicineBatch.expiry_date >= today_date,
            MedicineBatch.expiry_date <= expiring_cutoff,
            MedicineBatch.available_quantity > 0,
        )
        .count()
    )

    recent_payments = (
        db.query(Payment)
        .filter(Payment.pharmacy_id == ctx.pharmacy_id)
        .order_by(Payment.created_at.desc())
        .limit(8)
        .all()
    )

    # 7-day daily sales trend
    daily_trend = []
    for delta in range(6, -1, -1):
        day = today_date - timedelta(days=delta)
        day_sales = Decimal("0.00")
        day_orders = 0
        for o in orders:
            if o.status not in ("Cancelled", "Refunded") and o.created_at.date() == day:
                day_sales += o.total_amount
                day_orders += 1
        daily_trend.append(
            {
                "date": day.isoformat(),
                "sales": float(day_sales),
                "orders": day_orders,
            }
        )

    return {
        "todays_sales": float(today_sales),
        "total_revenue": float(total_revenue),
        "total_orders": total_orders,
        "pending_orders": pending_orders,
        "orders_awaiting_pharmacist": awaiting_pharmacist,
        "completed_orders": completed_orders,
        "pending_deliveries": pending_deliveries,
        "low_stock_medicines": low_stock_count,
        "expiring_medicines": expiring_count,
        "total_inventory_valuation": float(total_valuation),
        "recent_transactions": [
            {
                "id": str(p.id),
                "order_id": str(p.order_id),
                "amount": float(p.amount),
                "payment_method": p.payment_method,
                "status": p.status,
                "created_at": p.created_at,
            }
            for p in recent_payments
        ],
        "daily_trend": daily_trend,
    }
