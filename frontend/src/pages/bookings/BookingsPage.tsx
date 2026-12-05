import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { Modal } from "@/components/common/Modal";
import { StatusBadge } from "@/components/common/StatusBadge";
import { inventoryService } from "@/services/inventory.service";
import { operationsService } from "@/services/operations.service";
import { formatCurrency, formatDate } from "@/utils/format";

export function BookingsPage() {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    customer_id: "",
    slot_id: "",
    medicine_id: "",
    medicine_name: "",
    quantity: 1,
    booking_type: "scheduled_delivery",
    scheduled_date: new Date(Date.now() + 86400000).toISOString().slice(0, 10),
    time_slot_label: "10:00 - 12:00",
  });

  const { data: bookings = [] } = useQuery({
    queryKey: ["bookings"],
    queryFn: operationsService.listBookings,
  });
  const { data: slots = [] } = useQuery({
    queryKey: ["booking-slots"],
    queryFn: operationsService.listSlots,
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
      operationsService.createBooking({
        customer_id: form.customer_id,
        slot_id: form.slot_id || null,
        booking_type: form.booking_type,
        scheduled_date: form.scheduled_date,
        time_slot_label: form.time_slot_label,
        items: [
          {
            medicine_id: form.medicine_id || null,
            medicine_name: form.medicine_name,
            quantity: form.quantity,
          },
        ],
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["bookings"] });
      queryClient.invalidateQueries({ queryKey: ["booking-slots"] });
      setOpen(false);
    },
  });

  const convertMutation = useMutation({
    mutationFn: (id: string) => operationsService.convertBookingToOrder(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["bookings"] });
      queryClient.invalidateQueries({ queryKey: ["orders"] });
    },
  });

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-semibold text-ink">Bookings & Scheduled Slots</h2>
          <p className="text-sm text-stone-500">
            Schedule pickup/delivery slots with double-booking prevention and pharmacist Rx oversight.
          </p>
        </div>
        <button type="button" className="btn-primary" onClick={() => setOpen(true)}>
          <Plus className="h-4 w-4" />
          New Booking
        </button>
      </div>

      <div className="card-surface overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-khaki-50 border-b border-stone-200 text-xs text-stone-600">
            <tr>
              <th className="px-4 py-3">Code</th>
              <th className="px-4 py-3">Type</th>
              <th className="px-4 py-3">Date & Slot</th>
              <th className="px-4 py-3">Est. Amount</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-stone-100">
            {bookings.map((b) => (
              <tr key={b.id}>
                <td className="px-4 py-3 font-mono text-xs font-semibold">{b.booking_code}</td>
                <td className="px-4 py-3 text-xs">{b.booking_type}</td>
                <td className="px-4 py-3 text-xs">
                  {formatDate(b.scheduled_date)} • {b.time_slot_label}
                </td>
                <td className="px-4 py-3 font-semibold">{formatCurrency(b.estimated_amount)}</td>
                <td className="px-4 py-3">
                  <StatusBadge status={b.status} />
                </td>
                <td className="px-4 py-3">
                  {!b.order_id && (
                    <button
                      type="button"
                      onClick={() => convertMutation.mutate(b.id)}
                      className="btn-secondary text-xs py-1 px-2.5"
                    >
                      Convert to Order
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Create Scheduled Booking">
        <div className="space-y-3">
          <select
            className="input-field"
            value={form.customer_id}
            onChange={(e) => setForm({ ...form, customer_id: e.target.value })}
          >
            <option value="">Select customer...</option>
            {customers.map((c) => (
              <option key={c.id} value={c.id}>
                {c.full_name}
              </option>
            ))}
          </select>
          <select
            className="input-field"
            value={form.slot_id}
            onChange={(e) => setForm({ ...form, slot_id: e.target.value })}
          >
            <option value="">Select time slot (optional)...</option>
            {slots.map((s) => (
              <option key={s.id} value={s.id}>
                {s.slot_date} ({s.start_time}-{s.end_time}) [{s.booked_count}/{s.max_capacity}]
              </option>
            ))}
          </select>
          <select
            className="input-field"
            value={form.medicine_id}
            onChange={(e) => {
              const med = medicines.find((m) => m.id === e.target.value);
              setForm({
                ...form,
                medicine_id: e.target.value,
                medicine_name: med ? med.name : "",
              });
            }}
          >
            <option value="">Select medicine...</option>
            {medicines.map((m) => (
              <option key={m.id} value={m.id}>
                {m.name}
              </option>
            ))}
          </select>
          <div className="grid grid-cols-2 gap-3">
            <input
              type="date"
              className="input-field"
              value={form.scheduled_date}
              onChange={(e) => setForm({ ...form, scheduled_date: e.target.value })}
            />
            <input
              type="number"
              min={1}
              className="input-field"
              value={form.quantity}
              onChange={(e) => setForm({ ...form, quantity: Number(e.target.value) })}
            />
          </div>
          <button
            type="button"
            className="w-full btn-primary"
            disabled={!form.customer_id || !form.medicine_name}
            onClick={() => createMutation.mutate()}
          >
            Schedule Booking
          </button>
        </div>
      </Modal>
    </div>
  );
}
