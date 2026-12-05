"""Development-only seed script for Village One Smart Pharmacy."""
from datetime import date, time, timedelta
from decimal import Decimal

from app.core.permissions import (
    ALL_ROLES,
    ROLE_PHARMACIST,
    ROLE_PHARMACY_OWNER,
    ROLE_PHARMACY_STAFF,
)
from app.core.security import hash_password
from app.database.base import Base
from app.database.connection import SessionLocal, engine
import app.models  # noqa: F401
from app.models.auth import Role, User, UserRole
from app.models.booking import BookingSlot
from app.models.customer import Customer, CustomerAddress
from app.models.delivery import DeliveryPartner
from app.models.medicine import Medicine, MedicineCategory
from app.models.pharmacy import Pharmacy, PharmacyStaff
from app.models.purchasing import Supplier
from app.services.inventory_service import add_batch_stock


def seed_development_data() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        for role_name in ALL_ROLES:
            if not db.query(Role).filter(Role.name == role_name).first():
                db.add(Role(name=role_name, description=f"{role_name} role"))
        db.flush()

        owner = db.query(User).filter(User.email == "owner@villageone.in").first()
        if not owner:
            owner = User(
                email="owner@villageone.in",
                phone="+919800000001",
                full_name="Rajesh Sharma (Owner)",
                hashed_password=hash_password("VillageOne@123"),
                is_active=True,
                is_verified=True,
            )
            db.add(owner)
            db.flush()

        pharmacy = db.query(Pharmacy).filter(Pharmacy.slug == "village-one-koramangala").first()
        if not pharmacy:
            pharmacy = Pharmacy(
                name="Village One Pharmacy – Koramangala",
                slug="village-one-koramangala",
                owner_user_id=owner.id,
                phone="+918041234567",
                email="koramangala@villageone.in",
                address_line1="42, 4th Block, 80 Feet Road",
                city="Bengaluru",
                state="Karnataka",
                postal_code="560034",
                drug_license_number="KA-BLR-2026-88421",
                gstin="29AAACV1234F1Z5",
                operating_hours={"mon_sat": "08:30-22:00", "sun": "09:30-20:00"},
                delivery_radius_km=6.0,
            )
            db.add(pharmacy)
            db.flush()
            owner.default_pharmacy_id = pharmacy.id

            owner_role = db.query(Role).filter(Role.name == ROLE_PHARMACY_OWNER).first()
            db.add(UserRole(user_id=owner.id, role_id=owner_role.id, pharmacy_id=pharmacy.id))
            db.add(
                PharmacyStaff(
                    pharmacy_id=pharmacy.id,
                    user_id=owner.id,
                    staff_role=ROLE_PHARMACY_OWNER,
                    is_licensed_pharmacist=False,
                )
            )

        pharmacist = db.query(User).filter(User.email == "pharmacist@villageone.in").first()
        if not pharmacist:
            pharmacist = User(
                email="pharmacist@villageone.in",
                phone="+919800000002",
                full_name="Dr. Ananya Rao (Pharmacist)",
                hashed_password=hash_password("VillageOne@123"),
                default_pharmacy_id=pharmacy.id,
                is_active=True,
                is_verified=True,
            )
            db.add(pharmacist)
            db.flush()
            ph_role = db.query(Role).filter(Role.name == ROLE_PHARMACIST).first()
            db.add(UserRole(user_id=pharmacist.id, role_id=ph_role.id, pharmacy_id=pharmacy.id))
            db.add(
                PharmacyStaff(
                    pharmacy_id=pharmacy.id,
                    user_id=pharmacist.id,
                    staff_role=ROLE_PHARMACIST,
                    pharmacist_registration_number="KSPC-54921",
                    is_licensed_pharmacist=True,
                )
            )

        staff = db.query(User).filter(User.email == "staff@villageone.in").first()
        if not staff:
            staff = User(
                email="staff@villageone.in",
                phone="+919800000003",
                full_name="Kiran Kumar (Staff)",
                hashed_password=hash_password("VillageOne@123"),
                default_pharmacy_id=pharmacy.id,
                is_active=True,
                is_verified=True,
            )
            db.add(staff)
            db.flush()
            st_role = db.query(Role).filter(Role.name == ROLE_PHARMACY_STAFF).first()
            db.add(UserRole(user_id=staff.id, role_id=st_role.id, pharmacy_id=pharmacy.id))
            db.add(
                PharmacyStaff(
                    pharmacy_id=pharmacy.id,
                    user_id=staff.id,
                    staff_role=ROLE_PHARMACY_STAFF,
                    is_licensed_pharmacist=False,
                )
            )

        # Categories
        cat_otc = db.query(MedicineCategory).filter(
            MedicineCategory.pharmacy_id == pharmacy.id, MedicineCategory.name == "Pain & Fever"
        ).first()
        if not cat_otc:
            cat_otc = MedicineCategory(pharmacy_id=pharmacy.id, name="Pain & Fever", description="Analgesics & antipyretics")
            db.add(cat_otc)
            db.flush()

        cat_rx = db.query(MedicineCategory).filter(
            MedicineCategory.pharmacy_id == pharmacy.id, MedicineCategory.name == "Antibiotics"
        ).first()
        if not cat_rx:
            cat_rx = MedicineCategory(pharmacy_id=pharmacy.id, name="Antibiotics", description="Schedule H antibiotics")
            db.add(cat_rx)
            db.flush()

        # Supplier
        supplier = db.query(Supplier).filter(Supplier.pharmacy_id == pharmacy.id).first()
        if not supplier:
            supplier = Supplier(
                pharmacy_id=pharmacy.id,
                name="MedLife Distributors",
                company_name="MedLife Healthcare Pvt Ltd",
                contact_person="Suresh Menon",
                phone="+919845011223",
                email="orders@medlifedist.in",
                address="18 Peenya Industrial Area, Bengaluru",
                gstin="29AABCM5678L1Z2",
                license_details="KA-WHL-20B-9921",
            )
            db.add(supplier)
            db.flush()

        # Medicines & Batches
        sample_meds = [
            {
                "name": "Dolo 650 Tablet",
                "generic_name": "Paracetamol",
                "brand_name": "Dolo",
                "composition": "Paracetamol IP 650mg",
                "strength": "650mg",
                "dosage_form": "Tablet",
                "manufacturer": "Micro Labs Ltd",
                "sku": "MED-DOLO-650",
                "barcode": "8901234500011",
                "hsn_code": "30049099",
                "gst_rate": Decimal("12.00"),
                "prescription_required": False,
                "schedule_classification": "OTC",
                "mrp": Decimal("34.00"),
                "purchase_price": Decimal("24.00"),
                "selling_price": Decimal("32.00"),
                "category_id": cat_otc.id,
                "batch": "DL650-A1",
                "qty": 120,
                "expiry_days": 280,
            },
            {
                "name": "Augmentin 625 Duo Tablet",
                "generic_name": "Amoxicillin + Clavulanic Acid",
                "brand_name": "Augmentin",
                "composition": "Amoxicillin 500mg + Clavulanic Acid 125mg",
                "strength": "625mg",
                "dosage_form": "Tablet",
                "manufacturer": "GlaxoSmithKline",
                "sku": "MED-AUG-625",
                "barcode": "8901234500028",
                "hsn_code": "30041030",
                "gst_rate": Decimal("12.00"),
                "prescription_required": True,
                "schedule_classification": "H",
                "mrp": Decimal("223.00"),
                "purchase_price": Decimal("170.00"),
                "selling_price": Decimal("210.00"),
                "category_id": cat_rx.id,
                "batch": "AUG-H22",
                "qty": 45,
                "expiry_days": 45,
            },
            {
                "name": "Pan-D Capsule SR",
                "generic_name": "Pantoprazole + Domperidone",
                "brand_name": "Pan-D",
                "composition": "Pantoprazole 40mg + Domperidone 30mg",
                "strength": "40mg/30mg",
                "dosage_form": "Capsule",
                "manufacturer": "Alkem Laboratories",
                "sku": "MED-PAND-SR",
                "barcode": "8901234500035",
                "hsn_code": "30049099",
                "gst_rate": Decimal("12.00"),
                "prescription_required": True,
                "schedule_classification": "H",
                "mrp": Decimal("199.00"),
                "purchase_price": Decimal("145.00"),
                "selling_price": Decimal("185.00"),
                "category_id": cat_rx.id,
                "batch": "PD-901",
                "qty": 8,
                "expiry_days": 190,
            },
        ]

        for m in sample_meds:
            existing_med = db.query(Medicine).filter(
                Medicine.pharmacy_id == pharmacy.id, Medicine.sku == m["sku"]
            ).first()
            if not existing_med:
                med = Medicine(
                    pharmacy_id=pharmacy.id,
                    category_id=m["category_id"],
                    name=m["name"],
                    generic_name=m["generic_name"],
                    brand_name=m["brand_name"],
                    composition=m["composition"],
                    strength=m["strength"],
                    dosage_form=m["dosage_form"],
                    manufacturer=m["manufacturer"],
                    sku=m["sku"],
                    barcode=m["barcode"],
                    hsn_code=m["hsn_code"],
                    gst_rate=m["gst_rate"],
                    prescription_required=m["prescription_required"],
                    schedule_classification=m["schedule_classification"],
                    mrp=m["mrp"],
                    purchase_price=m["purchase_price"],
                    selling_price=m["selling_price"],
                    min_stock_level=15,
                )
                db.add(med)
                db.flush()
                add_batch_stock(
                    db,
                    pharmacy_id=pharmacy.id,
                    medicine_id=med.id,
                    supplier_id=supplier.id,
                    batch_number=m["batch"],
                    expiry_date=date.today() + timedelta(days=m["expiry_days"]),
                    purchase_quantity=m["qty"],
                    purchase_price=m["purchase_price"],
                    mrp=m["mrp"],
                    selling_price=m["selling_price"],
                    actor_user_id=owner.id,
                    notes="Development initial seed stock",
                )

        customer = db.query(Customer).filter(
            Customer.pharmacy_id == pharmacy.id, Customer.phone == "+919900112233"
        ).first()
        if not customer:
            customer = Customer(
                pharmacy_id=pharmacy.id,
                full_name="Meera Nair",
                phone="+919900112233",
                whatsapp_wa_id="919900112233",
                email="meera.nair@example.com",
                preferred_language="en",
                whatsapp_opt_in=True,
                refill_reminder_consent=True,
            )
            db.add(customer)
            db.flush()
            db.add(
                CustomerAddress(
                    pharmacy_id=pharmacy.id,
                    customer_id=customer.id,
                    label="Home",
                    address_line1="12, 1st Cross, Koramangala 4th Block",
                    city="Bengaluru",
                    state="Karnataka",
                    postal_code="560034",
                    is_default=True,
                )
            )

        if not db.query(DeliveryPartner).filter(DeliveryPartner.pharmacy_id == pharmacy.id).first():
            db.add(
                DeliveryPartner(
                    pharmacy_id=pharmacy.id,
                    full_name="Vikram Delivery",
                    phone="+919988776655",
                    partner_type="pharmacy_staff",
                    vehicle_number="KA-01-EV-4021",
                )
            )

        if not db.query(BookingSlot).filter(BookingSlot.pharmacy_id == pharmacy.id).first():
            tomorrow = date.today() + timedelta(days=1)
            db.add(
                BookingSlot(
                    pharmacy_id=pharmacy.id,
                    slot_date=tomorrow,
                    start_time=time(10, 0),
                    end_time=time(12, 0),
                    slot_type="delivery",
                    max_capacity=10,
                )
            )
            db.add(
                BookingSlot(
                    pharmacy_id=pharmacy.id,
                    slot_date=tomorrow,
                    start_time=time(17, 0),
                    end_time=time(19, 0),
                    slot_type="pickup",
                    max_capacity=15,
                )
            )

        db.commit()
        print("Development demo data seeded successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    seed_development_data()
