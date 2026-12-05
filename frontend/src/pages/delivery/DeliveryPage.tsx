import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { Modal } from "@/components/common/Modal";
import { StatusBadge } from "@/components/common/StatusBadge";
import { operationsService } from "@/services/operations.service";
import { orderService } from "@/services/order.service";
import { formatCurrency } from "@/utils/format";

export function DeliveryPage() {
  const queryClient = useQueryClient();
  const [partnerModal, setPartnerModal] = useState(false);
  const [orderId, setOrderId] = useState("");
  const [partnerId, setPartnerId] = useState("");
  const [partnerForm, setPartnerForm] = useState({
    full_name: "",
    phone: "",
    vehicle_number: "",
    partner_type: "pharmacy_staff",
  });

  const { data: assignments = [] } = useQuery({
    queryKey: ["deliveries"],
    queryFn: operationsService.listDeliveries,
  });
  const { data: partners = [] } = useQuery({
    queryKey: ["delivery-partners"],
    queryFn: operationsService.listDeliveryPartners,
  });
  const { data: orders = [] } = useQuery({
    queryKey: ["orders"],
    queryFn: () => orderService.listOrders(),
  });

  const addPartnerMutation = useMutation({
    mutationFn: () => operationsService.createDeliveryPartner(partnerForm),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["delivery-partners"] });
      setPartnerModal(false);
    },
  });

  const assignMutation = useMutation({
    mutationFn: () =>
      operationsService.assignDelivery({
        order_id: orderId,
        partner_id: partnerId || null,
        delivery_charge: 20,
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["deliveries"] }),
  });

  const statusMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      operationsService.updateDeliveryStatus(id, { status }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["deliveries"] });
      queryClient.invalidateQueries({ queryKey: ["orders"] });
    },
  });

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-semibold text-ink">Delivery Management</h2>
          <p className="text-sm text-stone-500">
            Assign delivery partners, confirm pickup, dispatch, and record proof of delivery.
          </p>
        </div>
        <button type="button" className="btn-primary" onClick={() => setPartnerModal(true)}>
          <Plus className="h-4 w-4" />
          Add Delivery Partner
        </button>
      </div>

      <div className="card-surface p-4 flex flex-wrap gap-3 items-center">
        <select
          className="input-field max-w-xs"
          value={orderId}
          onChange={(e) => setOrderId(e.target.value)}
        >
          <option value="">Select order to assign...</option>
          {orders.map((o) => (
            <option key={o.id} value={o.id}>
              {o.order_number} ({o.status})
            </option>
          ))}
        </select>
        <select
          className="input-field max-w-xs"
          value={partnerId}
          onChange={(e) => setPartnerId(e.target.value)}
        >
          <option value="">Select delivery partner...</option>
          {partners.map((p) => (
            <option key={p.id} value={p.id}>
              {p.full_name} ({p.vehicle_number || p.phone})
            </option>
          ))}
        </select>
        <button
          type="button"
          className="btn-primary"
          disabled={!orderId}
          onClick={() => assignMutation.mutate()}
        >
          Assign Delivery
        </button>
      </div>

      <div className="card-surface overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-khaki-50 border-b border-stone-200 text-xs text-stone-600">
            <tr>
              <th className="px-4 py-3">Order ID</th>
              <th className="px-4 py-3">Delivery Fee</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-stone-100">
            {assignments.map((a) => (
              <tr key={a.id}>
                <td className="px-4 py-3 font-mono text-xs">{a.order_id.slice(0, 8)}...</td>
                <td className="px-4 py-3">{formatCurrency(a.delivery_charge)}</td>
                <td className="px-4 py-3">
                  <StatusBadge status={a.status} />
                </td>
                <td className="px-4 py-3 flex gap-2">
                  {a.status === "assigned" && (
                    <button
                      type="button"
                      onClick={() => statusMutation.mutate({ id: a.id, status: "out_for_delivery" })}
                      className="btn-secondary text-xs py-1 px-2.5"
                    >
                      Dispatch
                    </button>
                  )}
                  {a.status !== "delivered" && (
                    <button
                      type="button"
                      onClick={() => statusMutation.mutate({ id: a.id, status: "delivered" })}
                      className="btn-primary text-xs py-1 px-2.5"
                    >
                      Mark Delivered
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal open={partnerModal} onClose={() => setPartnerModal(false)} title="Add Delivery Partner">
        <div className="space-y-3">
          <input
            className="input-field"
            placeholder="Full Name"
            value={partnerForm.full_name}
            onChange={(e) => setPartnerForm({ ...partnerForm, full_name: e.target.value })}
          />
          <input
            className="input-field"
            placeholder="Phone"
            value={partnerForm.phone}
            onChange={(e) => setPartnerForm({ ...partnerForm, phone: e.target.value })}
          />
          <input
            className="input-field"
            placeholder="Vehicle Number"
            value={partnerForm.vehicle_number}
            onChange={(e) => setPartnerForm({ ...partnerForm, vehicle_number: e.target.value })}
          />
          <button
            type="button"
            className="w-full btn-primary"
            disabled={!partnerForm.full_name || !partnerForm.phone}
            onClick={() => addPartnerMutation.mutate()}
          >
            Save Partner
          </button>
        </div>
      </Modal>
    </div>
  );
}
