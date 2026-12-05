import { apiRequest, getApiBaseUrl } from "./api";
import type {
  AIChatResponse,
  Booking,
  BookingSlot,
  Customer,
  DashboardOverview,
  DeliveryAssignment,
  DeliveryPartner,
  Invoice,
  Payment,
  PaymentGatewayStatus,
  PurchaseOrder,
  Supplier,
} from "@/types";

export const operationsService = {
  getOverview: () => apiRequest<DashboardOverview>("/analytics/overview"),

  listCustomers: (q?: string) =>
    apiRequest<Customer[]>(q ? `/customers?q=${encodeURIComponent(q)}` : "/customers"),

  createCustomer: (payload: Record<string, unknown>) =>
    apiRequest<Customer>("/customers", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listSuppliers: () => apiRequest<Supplier[]>("/suppliers"),

  createSupplier: (payload: Record<string, unknown>) =>
    apiRequest<Supplier>("/suppliers", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listPurchases: () => apiRequest<PurchaseOrder[]>("/purchases"),

  createPurchase: (payload: Record<string, unknown>) =>
    apiRequest<PurchaseOrder>("/purchases", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  receivePurchase: (purchaseId: string) =>
    apiRequest<PurchaseOrder>(`/purchases/${purchaseId}/receive`, { method: "POST" }),

  listInvoices: () => apiRequest<Invoice[]>("/billing/invoices"),

  getInvoicePdfUrl: (invoiceId: string) =>
    `${getApiBaseUrl()}/billing/invoices/${invoiceId}/pdf`,

  listPayments: () => apiRequest<Payment[]>("/payments"),

  getPaymentGateway: () => apiRequest<PaymentGatewayStatus>("/payments/gateway"),

  savePaymentGateway: (payload: {
    provider: string;
    mode: string;
    key_id?: string;
    key_secret?: string;
    webhook_secret?: string;
    upi_vpa?: string;
    cod_enabled: boolean;
    is_active: boolean;
  }) =>
    apiRequest<PaymentGatewayStatus>("/payments/gateway", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  initiatePayment: (orderId: string, paymentMethod: string) =>
    apiRequest<Payment>("/payments/initiate", {
      method: "POST",
      body: JSON.stringify({ order_id: orderId, payment_method: paymentMethod }),
    }),

  listBookings: () => apiRequest<Booking[]>("/bookings"),

  listSlots: () => apiRequest<BookingSlot[]>("/bookings/slots"),

  createSlot: (payload: Record<string, unknown>) =>
    apiRequest<BookingSlot>("/bookings/slots", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  createBooking: (payload: Record<string, unknown>) =>
    apiRequest<Booking>("/bookings", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  convertBookingToOrder: (bookingId: string) =>
    apiRequest(`/bookings/${bookingId}/convert-to-order`, { method: "POST" }),

  listDeliveryPartners: () => apiRequest<DeliveryPartner[]>("/delivery/partners"),

  createDeliveryPartner: (payload: Record<string, unknown>) =>
    apiRequest<DeliveryPartner>("/delivery/partners", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listDeliveries: () => apiRequest<DeliveryAssignment[]>("/delivery/assignments"),

  assignDelivery: (payload: Record<string, unknown>) =>
    apiRequest<DeliveryAssignment>("/delivery/assign", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateDeliveryStatus: (assignmentId: string, payload: Record<string, unknown>) =>
    apiRequest<DeliveryAssignment>(`/delivery/assignments/${assignmentId}/status`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  chatWithAI: (payload: { message: string; customer_id?: string; language?: string }) =>
    apiRequest<AIChatResponse>("/ai/assistant/chat", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listNotifications: () =>
    apiRequest<Array<{ id: string; category: string; title: string; message: string; severity: string; is_read: boolean; created_at: string }>>(
      "/admin/notifications"
    ),

  listAuditLogs: () =>
    apiRequest<Array<{ id: string; action: string; resource_type: string; resource_id?: string; created_at: string }>>(
      "/admin/audit-logs"
    ),
};
