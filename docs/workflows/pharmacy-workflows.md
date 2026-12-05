# Village One – Pharmacy & WhatsApp Ordering Workflows

## WhatsApp AI Ordering & Pharmacist Verification Flow

```mermaid
flowchart TD
    A[Customer sends WhatsApp message / Rx photo] --> B[Webhook verifies signature & deduplicates wamid]
    B --> C[LangGraph Order Understanding & Catalogue Discovery]
    C --> D[Inventory Agent checks non-expired FEFO stock]
    D --> E[Billing Agent computes deterministic estimate + GST]
    E --> F{Prescription Required?}
    F -- Yes --> G[Request / OCR Prescription & queue for Licensed Pharmacist]
    G --> H{Pharmacist Approves?}
    H -- Rejected --> I[Notify customer & cancel safely]
    H -- Approved --> J[Send Final Estimate & Confirm Request]
    F -- No --> J
    J --> K[Customer Approves -> Atomic FEFO Stock Reservation]
    K --> L[Razorpay UPI / Link / COD Payment]
    L --> M[Packing & Delivery Assignment -> Delivered]
```

## Compliance Guardrails

1. **No Auto-Substitution**: Alternatives are never substituted without pharmacist review and customer consent.
2. **Pharmacist Gate**: Only `pharmacist` (or `super_admin`) roles hold `prescription:approve`.
3. **Deterministic Billing**: LLMs never generate medicine prices, discounts, or GST amounts.
4. **Atomic FEFO & Zero Negative Stock**: Row-level locks (`FOR UPDATE`) + database `CHECK` constraints enforce stock integrity.
