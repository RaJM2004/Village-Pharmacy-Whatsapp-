# Village One – PostgreSQL Database Schema & ER Diagram

PostgreSQL is the single primary relational database. All tables use UUID primary keys, foreign keys, timestamps, and pharmacy-level tenant isolation (`pharmacy_id`).

```mermaid
erDiagram
    PHARMACIES ||--o{ PHARMACY_STAFF : employs
    PHARMACIES ||--o{ MEDICINES : catalogues
    PHARMACIES ||--o{ CUSTOMERS : serves
    PHARMACIES ||--o{ SUPPLIERS : buys_from
    MEDICINES ||--o{ MEDICINE_BATCHES : stocked_in
    MEDICINES ||--|| INVENTORY : summarized_in
    MEDICINE_BATCHES ||--o{ INVENTORY_TRANSACTIONS : tracks
    SUPPLIERS ||--o{ PURCHASE_ORDERS : fulfills
    PURCHASE_ORDERS ||--o{ PURCHASE_ORDER_ITEMS : contains
    CUSTOMERS ||--o{ CUSTOMER_ADDRESSES : has
    CUSTOMERS ||--o{ PRESCRIPTIONS : uploads
    CUSTOMERS ||--o{ ORDERS : places
    PRESCRIPTIONS ||--o{ PRESCRIPTION_ITEMS : extracts
    PRESCRIPTIONS ||--o{ PRESCRIPTION_REVIEWS : audited_by
    ORDERS ||--o{ ORDER_ITEMS : includes
    ORDERS ||--o{ ORDER_EVENTS : logs
    ORDERS ||--o{ INVOICES : billed_as
    INVOICES ||--o{ INVOICE_ITEMS : details
    ORDERS ||--o{ PAYMENTS : paid_via
    PAYMENTS ||--o{ REFUNDS : refunded_via
    ORDERS ||--o| DELIVERY_ASSIGNMENTS : delivered_by
    DELIVERY_PARTNERS ||--o{ DELIVERY_ASSIGNMENTS : executes
    CUSTOMERS ||--o{ BOOKINGS : schedules
    BOOKING_SLOTS ||--o{ BOOKINGS : allocates
    CUSTOMERS ||--o{ CONVERSATIONS : chats_in
    CONVERSATIONS ||--o{ WHATSAPP_MESSAGES : contains
```
