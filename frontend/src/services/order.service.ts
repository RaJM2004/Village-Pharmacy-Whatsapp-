import { apiRequest } from "./api";
import type { Order } from "@/types";

export const orderService = {
  listOrders: (statusFilter?: string) =>
    apiRequest<Order[]>(
      statusFilter ? `/orders?status_filter=${encodeURIComponent(statusFilter)}` : "/orders"
    ),

  createOrder: (payload: {
    customer_id: string;
    source?: string;
    fulfillment_type: "delivery" | "pickup";
    delivery_charge?: number;
    notes?: string;
    items: Array<{ medicine_id: string; quantity: number }>;
  }) =>
    apiRequest<Order>("/orders", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  confirmOrder: (orderId: string) =>
    apiRequest<Order>(`/orders/${orderId}/confirm`, { method: "POST" }),

  updateStatus: (orderId: string, status: string, comment?: string) =>
    apiRequest<Order>(`/orders/${orderId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status, comment }),
    }),
};
