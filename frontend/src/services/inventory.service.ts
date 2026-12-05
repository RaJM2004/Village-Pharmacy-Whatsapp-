import { apiRequest } from "./api";
import type {
  Batch,
  InventorySummary,
  InventoryTransaction,
  Medicine,
  MedicineCategory,
} from "@/types";

export const inventoryService = {
  listMedicines: (q?: string) =>
    apiRequest<Medicine[]>(q ? `/medicines?q=${encodeURIComponent(q)}` : "/medicines"),

  createMedicine: (payload: Record<string, unknown>) =>
    apiRequest<Medicine>("/medicines", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  deactivateMedicine: (id: string) =>
    apiRequest(`/medicines/${id}`, { method: "DELETE" }),

  listCategories: () => apiRequest<MedicineCategory[]>("/medicines/categories"),

  listInventory: (lowStockOnly = false) =>
    apiRequest<InventorySummary[]>(`/inventory?low_stock_only=${lowStockOnly}`),

  getValuation: () =>
    apiRequest<{
      total_valuation_inr: number;
      total_available_units: number;
      total_reserved_units: number;
      sku_count: number;
    }>("/inventory/valuation"),

  adjustStock: (payload: {
    medicine_id: string;
    batch_id?: string;
    quantity_delta: number;
    transaction_type: string;
    notes?: string;
  }) =>
    apiRequest<InventorySummary>("/inventory/adjust", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listTransactions: () => apiRequest<InventoryTransaction[]>("/inventory/transactions"),

  listBatches: () => apiRequest<Batch[]>("/batches"),

  listExpiringBatches: (withinDays = 60) =>
    apiRequest<Batch[]>(`/batches/expiring?within_days=${withinDays}`),

  listExpiredBatches: () => apiRequest<Batch[]>("/batches/expired"),

  addBatch: (payload: Record<string, unknown>) =>
    apiRequest<Batch>("/batches", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
