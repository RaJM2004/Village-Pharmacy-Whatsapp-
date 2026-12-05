import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Search } from "lucide-react";
import { Modal } from "@/components/common/Modal";
import { StatusBadge } from "@/components/common/StatusBadge";
import { inventoryService } from "@/services/inventory.service";
import { formatCurrency } from "@/utils/format";

export function MedicinesPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    name: "",
    generic_name: "",
    brand_name: "",
    strength: "",
    dosage_form: "Tablet",
    manufacturer: "",
    sku: "",
    barcode: "",
    gst_rate: "12.00",
    prescription_required: false,
    schedule_classification: "OTC",
    mrp: "100",
    purchase_price: "70",
    selling_price: "95",
    min_stock_level: 10,
  });

  const { data: medicines = [], isLoading } = useQuery({
    queryKey: ["medicines", search],
    queryFn: () => inventoryService.listMedicines(search || undefined),
  });

  const createMutation = useMutation({
    mutationFn: () => inventoryService.createMedicine(form),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["medicines"] });
      setOpen(false);
    },
  });

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold text-ink">Medicine Catalogue</h2>
          <p className="text-sm text-stone-500">
            Search by brand, generic composition, strength, SKU, or barcode.
          </p>
        </div>
        <button type="button" className="btn-primary" onClick={() => setOpen(true)}>
          <Plus className="h-4 w-4" />
          Add Medicine
        </button>
      </div>

      <div className="relative max-w-md">
        <Search className="h-4 w-4 text-stone-400 absolute left-3 top-2.5" />
        <input
          className="input-field pl-9"
          placeholder="Search medicine, generic, composition, barcode..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>

      <div className="card-surface overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-khaki-50 border-b border-stone-200 text-xs text-stone-600">
            <tr>
              <th className="px-4 py-3">Medicine</th>
              <th className="px-4 py-3">Generic / Composition</th>
              <th className="px-4 py-3">SKU</th>
              <th className="px-4 py-3">Schedule</th>
              <th className="px-4 py-3">MRP / Selling</th>
              <th className="px-4 py-3">Available</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-stone-100">
            {isLoading ? (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-stone-500">
                  Loading catalogue...
                </td>
              </tr>
            ) : (
              medicines.map((m) => (
                <tr key={m.id}>
                  <td className="px-4 py-3">
                    <div className="font-medium text-ink">{m.name}</div>
                    <div className="text-xs text-stone-500">
                      {m.dosage_form} • {m.strength || "-"} • {m.manufacturer || "-"}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-xs text-stone-600">{m.generic_name || m.composition || "-"}</td>
                  <td className="px-4 py-3 font-mono text-xs">{m.sku}</td>
                  <td className="px-4 py-3">
                    <StatusBadge
                      status={m.prescription_required ? `Rx (${m.schedule_classification})` : "OTC"}
                    />
                  </td>
                  <td className="px-4 py-3 text-xs">
                    <span className="line-through text-stone-400 mr-1.5">{formatCurrency(m.mrp)}</span>
                    <span className="font-semibold text-ink">{formatCurrency(m.selling_price)}</span>
                  </td>
                  <td className="px-4 py-3 font-semibold">{m.total_available}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Add Medicine to Catalogue">
        <div className="grid grid-cols-2 gap-3">
          <div className="col-span-2">
            <label className="block text-xs font-medium mb-1">Medicine Name</label>
            <input
              className="input-field"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Generic Name</label>
            <input
              className="input-field"
              value={form.generic_name}
              onChange={(e) => setForm({ ...form, generic_name: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">SKU</label>
            <input
              className="input-field"
              value={form.sku}
              onChange={(e) => setForm({ ...form, sku: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Strength</label>
            <input
              className="input-field"
              placeholder="500mg"
              value={form.strength}
              onChange={(e) => setForm({ ...form, strength: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Schedule</label>
            <select
              className="input-field"
              value={form.schedule_classification}
              onChange={(e) =>
                setForm({
                  ...form,
                  schedule_classification: e.target.value,
                  prescription_required: e.target.value !== "OTC",
                })
              }
            >
              <option value="OTC">OTC</option>
              <option value="H">Schedule H (Rx)</option>
              <option value="H1">Schedule H1 (Rx)</option>
              <option value="X">Schedule X (Rx)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">MRP (INR)</label>
            <input
              className="input-field"
              value={form.mrp}
              onChange={(e) => setForm({ ...form, mrp: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Selling Price (INR)</label>
            <input
              className="input-field"
              value={form.selling_price}
              onChange={(e) => setForm({ ...form, selling_price: e.target.value })}
            />
          </div>
          <button
            type="button"
            className="col-span-2 btn-primary mt-2"
            disabled={!form.name || !form.sku}
            onClick={() => createMutation.mutate()}
          >
            Create Medicine
          </button>
        </div>
      </Modal>
    </div>
  );
}
