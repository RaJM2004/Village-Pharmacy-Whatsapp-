import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { Modal } from "@/components/common/Modal";
import { StatusBadge } from "@/components/common/StatusBadge";
import { inventoryService } from "@/services/inventory.service";
import { operationsService } from "@/services/operations.service";
import { orderService } from "@/services/order.service";
import { formatCurrency, formatDateTime } from "@/utils/format";

export function OrdersPage() {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [form, setForm] = useState({
    customer_id: "",
    medicine_id: "",
    quantity: 1,
    fulfillment_type: "delivery" as "delivery" | "pickup",
  });

  const { data: orders = [] } = useQuery({
    queryKey: ["orders"],
    queryFn: () => orderService.listOrders(),
  });
  const { data: customers = [] } = useQuery({
    queryKey: ["customers"],
    queryFn: () => operationsService.listCustomers(),
  });
  const { data: medicines = [] } = useQuery({
    queryKey: ["medicines"],
    queryFn: () => inventoryService.listMedicines(),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      orderService.createOrder({
        customer_id: form.customer_id,
        fulfillment_type: form.fulfillment_type,
        items: [{ medicine_id: form.medicine_id, quantity: form.quantity }],
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["orders"] });
      queryClient.invalidateQueries({ queryKey: ["overview"] });
      setOpen(false);
      setErrorMsg(null);
    },
    onError: (err) => setErrorMsg(err instanceof Error ? err.message : "Order failed"),
  });

  const confirmMutation = useMutation({
    mutationFn: (id: string) => orderService.confirmOrder(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["orders"] });
      queryClient.invalidateQueries({ queryKey: ["inventory"] });
      setErrorMsg(null);
    },
    onError: (err) => setErrorMsg(err instanceof Error ? err.message : "Confirmation blocked"),
  });

  const statusMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      orderService.updateStatus(id, status),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["orders"] });
      queryClient.invalidateQueries({ queryKey: ["inventory"] });
    },
  });

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-semibold text-ink">Order Management</h2>
          <p className="text-sm text-stone-500">
            End-to-end fulfillment with prescription gating, FEFO reservation, and billing.
          </p>
        </div>
        <button type="button" className="btn-primary" onClick={() => setOpen(true)}>
          <Plus className="h-4 w-4" />
          New Order
        </button>
      </div>

      {errorMsg && (
        <div className="rounded-lg bg-rose-50 border border-rose-200 px-4 py-2.5 text-xs text-rose-700">
          {errorMsg}
        </div>
      )}

      <div className="card-surface overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-khaki-50 border-b border-stone-200 text-xs text-stone-600">
            <tr>
              <th className="px-4 py-3">Order #</th>
              <th className="px-4 py-3">Items</th>
              <th className="px-4 py-3">Rx Gate</th>
              <th className="px-4 py-3">Total</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-stone-100">
            {orders.map((o) => (
              <tr key={o.id}>
                <td className="px-4 py-3">
                  <div className="font-mono text-xs font-semibold">{o.order_number}</div>
                  <div className="text-[11px] text-stone-500">{formatDateTime(o.created_at)}</div>
                </td>
                <td className="px-4 py-3 text-xs">
                  {o.items.map((i) => `${i.medicine_name} x${i.quantity}`).join(", ")}
                </td>
                <td className="px-4 py-3 text-xs">
                  {o.requires_prescription
                    ? o.pharmacist_approved
                      ? "Approved by Pharmacist"
                      : "Needs Pharmacist Review"
                    : "OTC"}
                </td>
                <td className="px-4 py-3 font-semibold">{formatCurrency(o.total_amount)}</td>
                <td className="px-4 py-3">
                  <StatusBadge status={o.status} />
                </td>
                <td className="px-4 py-3">
                  <div className="flex flex-wrap gap-1.5">
                    {!o.customer_confirmed && o.status !== "Cancelled" && (
                      <button
                        type="button"
                        onClick={() => confirmMutation.mutate(o.id)}
                        className="btn-primary text-xs py-1 px-2.5"
                      >
                        Confirm & Reserve
                      </button>
                    )}
                    {o.status === "Confirmed" && (
                      <button
                        type="button"
                        onClick={() => statusMutation.mutate({ id: o.id, status: "Packing" })}
                        className="btn-secondary text-xs py-1 px-2.5"
                      >
                        Pack
                      </button>
                    )}
                    {o.status === "Packing" && (
                      <button
                        type="button"
                        onClick={() => statusMutation.mutate({ id: o.id, status: "Completed" })}
                        className="btn-secondary text-xs py-1 px-2.5"
                      >
                        Complete
                      </button>
                    )}
                    {o.status !== "Cancelled" && o.status !== "Completed" && (
                      <button
                        type="button"
                        onClick={() => statusMutation.mutate({ id: o.id, status: "Cancelled" })}
                        className="text-xs text-rose-600 hover:underline px-2"
                      >
                        Cancel
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Create Order & Estimate">
        <div className="space-y-3">
          <select
            className="input-field"
            value={form.customer_id}
            onChange={(e) => setForm({ ...form, customer_id: e.target.value })}
          >
            <option value="">Select customer...</option>
            {customers.map((c) => (
              <option key={c.id} value={c.id}>
                {c.full_name} ({c.phone})
              </option>
            ))}
          </select>
          <select
            className="input-field"
            value={form.medicine_id}
            onChange={(e) => setForm({ ...form, medicine_id: e.target.value })}
          >
            <option value="">Select medicine...</option>
            {medicines.map((m) => (
              <option key={m.id} value={m.id}>
                {m.name} — {formatCurrency(m.selling_price)} (Stock: {m.total_available})
              </option>
            ))}
          </select>
          <div className="grid grid-cols-2 gap-3">
            <input
              type="number"
              min={1}
              className="input-field"
              value={form.quantity}
              onChange={(e) => setForm({ ...form, quantity: Number(e.target.value) })}
            />
            <select
              className="input-field"
              value={form.fulfillment_type}
              onChange={(e) =>
                setForm({ ...form, fulfillment_type: e.target.value as "delivery" | "pickup" })
              }
            >
              <option value="delivery">Home Delivery</option>
              <option value="pickup">Store Pickup</option>
            </select>
          </div>
          <button
            type="button"
            className="w-full btn-primary"
            disabled={!form.customer_id || !form.medicine_id}
            onClick={() => createMutation.mutate()}
          >
            Create Order & Estimate
          </button>
        </div>
      </Modal>
    </div>
  );
}
