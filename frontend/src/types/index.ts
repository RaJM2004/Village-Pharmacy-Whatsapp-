export interface User {
  id: string;
  email: string;
  phone?: string | null;
  full_name: string;
  is_active: boolean;
  is_verified: boolean;
  default_pharmacy_id?: string | null;
  roles: string[];
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: User;
}

export interface Pharmacy {
  id: string;
  name: string;
  slug: string;
  phone: string;
  email?: string | null;
  address_line1: string;
  city: string;
  state: string;
  postal_code: string;
  country: string;
  drug_license_number: string;
  gstin?: string | null;
  operating_hours?: Record<string, string> | null;
  delivery_radius_km: number;
  is_active: boolean;
}

export interface MedicineCategory {
  id: string;
  name: string;
  description?: string | null;
}

export interface Medicine {
  id: string;
  pharmacy_id: string;
  category_id?: string | null;
  name: string;
  generic_name?: string | null;
  brand_name?: string | null;
  composition?: string | null;
  strength?: string | null;
  dosage_form?: string | null;
  manufacturer?: string | null;
  sku: string;
  barcode?: string | null;
  hsn_code?: string | null;
  gst_rate: number | string;
  prescription_required: boolean;
  schedule_classification: string;
  mrp: number | string;
  purchase_price: number | string;
  selling_price: number | string;
  min_stock_level: number;
  is_active: boolean;
  total_available: number;
  total_reserved: number;
  created_at: string;
}

export interface Batch {
  id: string;
  medicine_id: string;
  medicine_name?: string | null;
  batch_number: string;
  manufacturing_date?: string | null;
  expiry_date: string;
  purchase_quantity: number;
  available_quantity: number;
  reserved_quantity: number;
  purchase_price: number | string;
  mrp: number | string;
  selling_price: number | string;
  is_active: boolean;
}

export interface InventorySummary {
  id: string;
  medicine_id: string;
  medicine_name?: string | null;
  sku?: string | null;
  min_stock_level: number;
  total_available: number;
  total_reserved: number;
  valuation_amount: number | string;
  is_low_stock: boolean;
}

export interface InventoryTransaction {
  id: string;
  medicine_id: string;
  batch_id?: string | null;
  transaction_type: string;
  quantity_delta: number;
  balance_after: number;
  reference_type?: string | null;
  notes?: string | null;
  created_at: string;
}

export interface Supplier {
  id: string;
  name: string;
  company_name: string;
  contact_person?: string | null;
  phone: string;
  email?: string | null;
  address?: string | null;
  gstin?: string | null;
  license_details?: string | null;
  outstanding_balance: number | string;
}

export interface PurchaseOrder {
  id: string;
  supplier_id: string;
  po_number: string;
  invoice_number?: string | null;
  status: string;
  order_date: string;
  received_date?: string | null;
  total_amount: number | string;
  paid_amount: number | string;
  payment_status: string;
}

export interface Customer {
  id: string;
  full_name: string;
  phone: string;
  whatsapp_wa_id?: string | null;
  email?: string | null;
  preferred_language: string;
  whatsapp_opt_in: boolean;
  refill_reminder_consent: boolean;
  created_at: string;
}

export interface PrescriptionItem {
  id: string;
  extracted_name: string;
  extracted_strength?: string | null;
  extracted_dosage?: string | null;
  extracted_quantity?: number | null;
  matched_medicine_id?: string | null;
  confidence_score?: number | null;
  is_uncertain: boolean;
  pharmacist_approved?: boolean | null;
}

export interface Prescription {
  id: string;
  customer_id: string;
  order_id?: string | null;
  file_name: string;
  mime_type: string;
  status: string;
  ocr_raw_text?: string | null;
  doctor_name?: string | null;
  review_notes?: string | null;
  items: PrescriptionItem[];
  created_at: string;
}

export interface OrderItem {
  id: string;
  medicine_id: string;
  batch_id?: string | null;
  medicine_name: string;
  quantity: number;
  unit_mrp: number | string;
  unit_price: number | string;
  gst_rate: number | string;
  gst_amount: number | string;
  line_total: number | string;
  requires_prescription: boolean;
}

export interface Order {
  id: string;
  customer_id: string;
  order_number: string;
  source: string;
  fulfillment_type: string;
  status: string;
  requires_prescription: boolean;
  pharmacist_approved: boolean;
  customer_confirmed: boolean;
  stock_reserved: boolean;
  subtotal_amount: number | string;
  discount_amount: number | string;
  tax_amount: number | string;
  delivery_charge: number | string;
  total_amount: number | string;
  items: OrderItem[];
  created_at: string;
}

export interface Invoice {
  id: string;
  order_id: string;
  customer_id: string;
  invoice_number: string;
  is_estimate: boolean;
  subtotal_amount: number | string;
  discount_amount: number | string;
  gst_amount: number | string;
  delivery_charge: number | string;
  total_amount: number | string;
  payment_status: string;
  issued_at: string;
}

export interface Payment {
  id: string;
  order_id: string;
  provider: string;
  payment_method: string;
  provider_order_id?: string | null;
  provider_payment_id?: string | null;
  payment_link_url?: string | null;
  amount: number | string;
  status: string;
  verified_via_webhook: boolean;
  created_at: string;
}

export interface BookingSlot {
  id: string;
  slot_date: string;
  start_time: string;
  end_time: string;
  slot_type: string;
  max_capacity: number;
  booked_count: number;
}

export interface Booking {
  id: string;
  customer_id: string;
  order_id?: string | null;
  booking_code: string;
  booking_type: string;
  scheduled_date: string;
  time_slot_label: string;
  status: string;
  estimated_amount: number | string;
  is_repeat_refill: boolean;
  requires_pharmacist_review: boolean;
}

export interface DeliveryPartner {
  id: string;
  full_name: string;
  phone: string;
  partner_type: string;
  vehicle_number?: string | null;
  is_available: boolean;
}

export interface DeliveryAssignment {
  id: string;
  order_id: string;
  partner_id?: string | null;
  delivery_charge: number | string;
  status: string;
  recipient_name?: string | null;
  created_at: string;
}

export interface WhatsAppAccountStatus {
  connected: boolean;
  phone_number_id: string;
  business_account_id: string;
  display_phone_number: string;
  verify_token: string;
  has_access_token: boolean;
  has_app_secret: boolean;
  is_active: boolean;
  webhook_url: string;
}

export interface PaymentGatewayStatus {
  connected: boolean;
  provider: "razorpay" | "cashfree" | "upi_direct";
  mode: "test" | "live";
  masked_key_id: string;
  has_key_secret: boolean;
  has_webhook_secret: boolean;
  upi_vpa: string;
  cod_enabled: boolean;
  is_active: boolean;
  webhook_url: string;
}

export interface WhatsAppConversation {
  id: string;
  customer_id: string;
  customer_name: string;
  customer_phone: string;
  status: string;
  last_customer_message_at?: string | null;
}

export interface WhatsAppMessage {
  id: string;
  conversation_id: string;
  direction: string;
  message_type: string;
  content?: string | null;
  delivery_status: string;
  created_at: string;
}

export interface AIChatResponse {
  intent: string;
  reply_text: string;
  extracted_items: Record<string, unknown>[];
  matched_medicines: Record<string, unknown>[];
  estimated_bill?: {
    subtotal_amount: number;
    tax_amount: number;
    total_amount: number;
    line_items: Array<{
      medicine_name: string;
      quantity: number;
      unit_price: number;
      gst_amount: number;
      line_total: number;
    }>;
  } | null;
  requires_prescription: boolean;
  requires_pharmacist_review: boolean;
  safety_notice?: string | null;
}

export interface DashboardOverview {
  todays_sales: number;
  total_revenue: number;
  total_orders: number;
  pending_orders: number;
  orders_awaiting_pharmacist: number;
  completed_orders: number;
  pending_deliveries: number;
  low_stock_medicines: number;
  expiring_medicines: number;
  total_inventory_valuation: number;
  recent_transactions: Array<{
    id: string;
    order_id: string;
    amount: number;
    payment_method: string;
    status: string;
    created_at: string;
  }>;
  daily_trend: Array<{
    date: string;
    sales: number;
    orders: number;
  }>;
}
