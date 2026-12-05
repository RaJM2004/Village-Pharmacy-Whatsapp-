import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { Modal } from "@/components/common/Modal";
import { StatusBadge } from "@/components/common/StatusBadge";
import { inventoryService } from "@/services/inventory.service";
import { operationsService } from "@/services/operations.service";
import { formatCurrency, formatDate } from "@/utils/format";

export function SuppliersPage() {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    name: "",
    company_name: "",
    contact_person: "",
    phone: "",
    email: "",
    gstin: "",
  });

  const { data: suppliers = [] } = useQuery({
    queryKey: ["suppliers"],
    queryFn: operationsService.listSuppliers,
  });

  const createMutation = useMutation({
    mutationFn: () => operationsService.createSupplier(form),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["suppliers"] });
      setOpen(false);
    },
  });

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-semibold text-ink">Suppliers</h2>
          <p className="text-sm text-stone-500">Manage licensed distributors and payable balances.</p>
        </div>
        <button type="button" className="btn-primary" onClick={() => setOpen(true)}>
          <Plus className="h-4 w-4" />
          Add Supplier
        </button>
      </div>

      <div className="card-surface overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-khaki-50 border-b border-stone-200 text-xs text-stone-600">
            <tr>
              <th className="px-4 py-3">Supplier</th>
              <th className="px-4 py-3">Company</th>
              <th className="px-4 py-3">Phone</th>
              <th className="px-4 py-3">GSTIN</th>
              <th className="px-4 py-3">Outstanding Balance</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-stone-100">
            {suppliers.map((s) => (
              <tr key={s.id}>
                <td className="px-4 py-3 font-medium">{s.name}</td>
                <td className="px-4 py-3 text-stone-600">{s.company_name}</td>
                <td className="px-4 py-3">{s.phone}</td>
                <td className="px-4 py-3 font-mono text-xs">{s.gstin || "-"}</td>
                <td className="px-4 py-3 font-semibold">{formatCurrency(s.outstanding_balance)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Add Supplier">
        <div className="space-y-3">
          <input
            className="input-field"
            placeholder="Supplier Name"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
          />
          <input
            className="input-field"
            placeholder="Company Name"
            value={form.company_name}
            onChange={(e) => setForm({ ...form, company_name: e.target.value })}
          />
          <input
            className="input-field"
            placeholder="Phone"
            value={form.phone}
            onChange={(e) => setForm({ ...form, phone: e.target.value })}
          />
          <input
            className="input-field"
            placeholder="GSTIN (Optional)"
            value={form.gstin}
            onChange={(e) => setForm({ ...form, gstin: e.target.value })}
          />
          <button
            type="button"
            className="w-full btn-primary"
            disabled={!form.name || !form.company_name || !form.phone}
            onClick={() => createMutation.mutate()}
          >
            Save Supplier
          </button>
        </div>
      </Modal>
    </div>
  );
}

export function PurchasesPage() {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    supplier_id: "",
    medicine_id: "",
    batch_number: "",
    expiry_date: "",
    quantity: 50,
    purchase_price: "40",
    mrp: "70",
    selling_price: "65",
  });

  const { data: purchases = [] } = useQuery({
    queryKey: ["purchases"],
    queryFn: operationsService.listPurchases,
  });
  const { data: suppliers = [] } = useQuery({
    queryKey: ["suppliers"],
    queryFn: operationsService.listSuppliers,
  });
  const { data: medicines = [] } = useQuery({
    queryKey: ["medicines"],
    queryFn: () => inventoryService.listMedicines(),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      operationsService.createPurchase({
        supplier_id: form.supplier_id,
        order_date: new Date().toISOString().slice(0, 10),
        items: [
          {
            medicine_id: form.medicine_id,
            batch_number: form.batch_number,
            expiry_date: form.expiry_date,
            quantity: form.quantity,
            purchase_price: form.purchase_price,
            mrp: form.mrp,
            selling_price: form.selling_price,
          },
        ],
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["purchases"] });
      setOpen(false);
    },
  });

  const receiveMutation = useMutation({
    mutationFn: (id: string) => operationsService.receivePurchase(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["purchases"] });
      queryClient.invalidateQueries({ queryKey: ["inventory"] });
      queryClient.invalidateQueries({ queryKey: ["batches"] });
    },
  });

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-semibold text-ink">Purchase Management</h2>
          <p className="text-sm text-stone-500">
            Create supplier purchase orders and receive stock directly into FEFO batches.
          </p>
        </div>
        <button type="button" className="btn-primary" onClick={() => setOpen(true)}>
          <Plus className="h-4 w-4" />
          New Purchase Order
        </button>
      </div>

      <div className="card-surface overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-khaki-50 border-b border-stone-200 text-xs text-stone-600">
            <tr>
              <th className="px-4 py-3">PO Number</th>
              <th className="px-4 py-3">Order Date</th>
              <th className="px-4 py-3">Total</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Payment</th>
              <th className="px-4 py-3">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-stone-100">
            {purchases.map((po) => (
              <tr key={po.id}>
                <td className="px-4 py-3 font-mono text-xs font-semibold">{po.po_number}</td>
                <td className="px-4 py-3">{formatDate(po.order_date)}</td>
                <td className="px-4 py-3 font-semibold">{formatCurrency(po.total_amount)}</td>
                <td className="px-4 py-3">
                  <StatusBadge status={po.status} />
                </td>
                <td className="px-4 py-3">
                  <StatusBadge status={po.payment_status} />
                </td>
                <td className="px-4 py-3">
                  {po.status !== "received" && (
                    <button
                      type="button"
                      onClick={() => receiveMutation.mutate(po.id)}
                      className="btn-secondary text-xs py-1 px-2.5"
                    >
                      Receive Stock
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Create Purchase Order">
        <div className="space-y-3">
          <select
            className="input-field"
            value={form.supplier_id}
            onChange={(e) => setForm({ ...form, supplier_id: e.target.value })}
          >
            <option value="">Select supplier...</option>
            {suppliers.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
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
                {m.name}
              </option>
            ))}
          </select>
          <div className="grid grid-cols-2 gap-3">
            <input
              className="input-field"
              placeholder="Batch #"
              value={form.batch_number}
              onChange={(e) => setForm({ ...form, batch_number: e.target.value })}
            />
            <input
              type="date"
              className="input-field"
              value={form.expiry_date}
              onChange={(e) => setForm({ ...form, expiry_date: e.target.value })}
            />
            <input
              type="number"
              className="input-field"
              placeholder="Quantity"
              value={form.quantity}
              onChange={(e) => setForm({ ...form, quantity: Number(e.target.value) })}
            />
            <input
              className="input-field"
              placeholder="Purchase Price"
              value={form.purchase_price}
              onChange={(e) => setForm({ ...form, purchase_price: e.target.value })}
            />
          </div>
          <button
            type="button"
            className="w-full btn-primary"
            disabled={!form.supplier_id || !form.medicine_id || !form.batch_number || !form.expiry_date}
            onClick={() => createMutation.mutate()}
          >
            Create PO
          </button>
        </div>
      </Modal>
    </div>
  );
}
