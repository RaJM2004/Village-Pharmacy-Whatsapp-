import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Search } from "lucide-react";
import { Modal } from "@/components/common/Modal";
import { StatusBadge } from "@/components/common/StatusBadge";
import { operationsService } from "@/services/operations.service";

export function CustomersPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    full_name: "",
    phone: "",
    email: "",
    preferred_language: "en",
    whatsapp_opt_in: true,
    refill_reminder_consent: false,
  });

  const { data: customers = [] } = useQuery({
    queryKey: ["customers", search],
    queryFn: () => operationsService.listCustomers(search || undefined),
  });

  const createMutation = useMutation({
    mutationFn: () => operationsService.createCustomer(form),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["customers"] });
      setOpen(false);
    },
  });

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-semibold text-ink">Customers</h2>
          <p className="text-sm text-stone-500">
            Pharmacy customer profiles, WhatsApp opt-in, and refill consent preferences.
          </p>
        </div>
        <button type="button" className="btn-primary" onClick={() => setOpen(true)}>
          <Plus className="h-4 w-4" />
          Add Customer
        </button>
      </div>

      <div className="relative max-w-sm">
        <Search className="h-4 w-4 text-stone-400 absolute left-3 top-2.5" />
        <input
          className="input-field pl-9"
          placeholder="Search customer name or phone..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>

      <div className="card-surface overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-khaki-50 border-b border-stone-200 text-xs text-stone-600">
            <tr>
              <th className="px-4 py-3">Name</th>
              <th className="px-4 py-3">Phone</th>
              <th className="px-4 py-3">Language</th>
              <th className="px-4 py-3">WhatsApp Opt-In</th>
              <th className="px-4 py-3">Refill Consent</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-stone-100">
            {customers.map((c) => (
              <tr key={c.id}>
                <td className="px-4 py-3 font-medium">{c.full_name}</td>
                <td className="px-4 py-3">{c.phone}</td>
                <td className="px-4 py-3 uppercase text-xs">{c.preferred_language}</td>
                <td className="px-4 py-3">
                  <StatusBadge status={c.whatsapp_opt_in ? "Opted In" : "Opted Out"} />
                </td>
                <td className="px-4 py-3">
                  <StatusBadge status={c.refill_reminder_consent ? "Consented" : "No"} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Add Customer">
        <div className="space-y-3">
          <input
            className="input-field"
            placeholder="Full Name"
            value={form.full_name}
            onChange={(e) => setForm({ ...form, full_name: e.target.value })}
          />
          <input
            className="input-field"
            placeholder="Phone (+91...)"
            value={form.phone}
            onChange={(e) => setForm({ ...form, phone: e.target.value })}
          />
          <label className="flex items-center gap-2 text-xs">
            <input
              type="checkbox"
              checked={form.whatsapp_opt_in}
              onChange={(e) => setForm({ ...form, whatsapp_opt_in: e.target.checked })}
            />
            WhatsApp Ordering & Notifications Opt-In
          </label>
          <label className="flex items-center gap-2 text-xs">
            <input
              type="checkbox"
              checked={form.refill_reminder_consent}
              onChange={(e) => setForm({ ...form, refill_reminder_consent: e.target.checked })}
            />
            Refill Reminder Consent
          </label>
          <button
            type="button"
            className="w-full btn-primary"
            disabled={!form.full_name || !form.phone}
            onClick={() => createMutation.mutate()}
          >
            Save Customer
          </button>
        </div>
      </Modal>
    </div>
  );
}
