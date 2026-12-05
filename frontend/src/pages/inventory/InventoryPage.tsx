import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Layers, PackagePlus, Search } from "lucide-react";
import { Modal } from "@/components/common/Modal";
import { StatusBadge } from "@/components/common/StatusBadge";
import { inventoryService } from "@/services/inventory.service";
import { formatCurrency, formatDate, formatDateTime } from "@/utils/format";

export function InventoryPage({ defaultTab = "inventory" }: { defaultTab?: "inventory" | "batches" | "stock" }) {
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<"inventory" | "batches" | "stock">(defaultTab);
  const [lowStockOnly, setLowStockOnly] = useState(false);
  const [batchModalOpen, setBatchModalOpen] = useState(false);
  const [adjustModalOpen, setAdjustModalOpen] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [batchForm, setBatchForm] = useState({
    medicine_id: "",
    batch_number: "",
    expiry_date: "",
    purchase_quantity: 20,
    purchase_price: "50",
    mrp: "80",
    selling_price: "75",
  });

  const [adjustForm, setAdjustForm] = useState({
    medicine_id: "",
    quantity_delta: 5,
    transaction_type: "stock_in",
    notes: "",
  });

  const { data: inventory = [] } = useQuery({
    queryKey: ["inventory", lowStockOnly],
    queryFn: () => inventoryService.listInventory(lowStockOnly),
  });
  const { data: medicines = [] } = useQuery({
    queryKey: ["medicines"],
    queryFn: () => inventoryService.listMedicines(),
  });
  const { data: batches = [] } = useQuery({
    queryKey: ["batches"],
    queryFn: inventoryService.listBatches,
  });
  const { data: expiring = [] } = useQuery({
    queryKey: ["batches-expiring"],
    queryFn: () => inventoryService.listExpiringBatches(60),
  });
  const { data: transactions = [] } = useQuery({
    queryKey: ["inventory-transactions"],
    queryFn: inventoryService.listTransactions,
  });

  const addBatchMutation = useMutation({
    mutationFn: () => inventoryService.addBatch(batchForm),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["inventory"] });
      queryClient.invalidateQueries({ queryKey: ["batches"] });
      queryClient.invalidateQueries({ queryKey: ["batches-expiring"] });
      queryClient.invalidateQueries({ queryKey: ["inventory-transactions"] });
      setBatchModalOpen(false);
      setErrorMsg(null);
    },
    onError: (err) => setErrorMsg(err instanceof Error ? err.message : "Failed to add batch"),
  });

  const adjustMutation = useMutation({
    mutationFn: () => inventoryService.adjustStock(adjustForm),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["inventory"] });
      queryClient.invalidateQueries({ queryKey: ["batches"] });
      queryClient.invalidateQueries({ queryKey: ["inventory-transactions"] });
      setAdjustModalOpen(false);
      setErrorMsg(null);
    },
    onError: (err) => setErrorMsg(err instanceof Error ? err.message : "Stock adjustment failed"),
  });

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold text-ink">Inventory, Batches & FEFO Stock</h2>
          <p className="text-sm text-stone-500">
            Batch-level expiry tracking with atomic FEFO reservation and zero negative-stock enforcement.
          </p>
        </div>
        <div className="flex gap-2">
          <button type="button" className="btn-secondary" onClick={() => setAdjustModalOpen(true)}>
            Adjust Stock
          </button>
          <button type="button" className="btn-primary" onClick={() => setBatchModalOpen(true)}>
            <PackagePlus className="h-4 w-4" />
            Add Batch Stock
          </button>
        </div>
      </div>

      <div className="flex gap-2 border-b border-stone-200 pb-2">
        {(["inventory", "batches", "stock"] as const).map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => setTab(t)}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium capitalize ${
              tab === t ? "bg-sage-600 text-white" : "bg-white text-stone-600 border border-stone-200"
            }`}
          >
            {t === "inventory" ? "Stock Summary" : t === "batches" ? `Batches (${batches.length})` : "Transactions"}
          </button>
        ))}
        <label className="ml-auto flex items-center gap-2 text-xs text-stone-600">
          <input
            type="checkbox"
            checked={lowStockOnly}
            onChange={(e) => setLowStockOnly(e.target.checked)}
          />
          Low Stock Only
        </label>
      </div>

      {expiring.length > 0 && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-800">
          <strong>Expiry Alert:</strong> {expiring.length} batch(es) expiring within the next 60 days.
        </div>
      )}

      {tab === "inventory" && (
        <div className="card-surface overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-khaki-50 border-b border-stone-200 text-xs text-stone-600">
              <tr>
                <th className="px-4 py-3">Medicine</th>
                <th className="px-4 py-3">SKU</th>
                <th className="px-4 py-3">Available</th>
                <th className="px-4 py-3">Reserved</th>
                <th className="px-4 py-3">Min Level</th>
                <th className="px-4 py-3">Valuation</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {inventory.map((row) => (
                <tr key={row.id}>
                  <td className="px-4 py-3 font-medium">{row.medicine_name || row.medicine_id}</td>
                  <td className="px-4 py-3 text-stone-500">{row.sku || "-"}</td>
                  <td className="px-4 py-3 font-semibold">{row.total_available}</td>
                  <td className="px-4 py-3 text-stone-600">{row.total_reserved}</td>
                  <td className="px-4 py-3 text-stone-500">{row.min_stock_level}</td>
                  <td className="px-4 py-3">{formatCurrency(row.valuation_amount)}</td>
                  <td className="px-4 py-3">
                    <StatusBadge status={row.is_low_stock ? "Low Stock" : "Healthy"} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "batches" && (
        <div className="card-surface overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-khaki-50 border-b border-stone-200 text-xs text-stone-600">
              <tr>
                <th className="px-4 py-3">Medicine</th>
                <th className="px-4 py-3">Batch #</th>
                <th className="px-4 py-3">Expiry Date</th>
                <th className="px-4 py-3">Available</th>
                <th className="px-4 py-3">Reserved</th>
                <th className="px-4 py-3">Selling Price</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {batches.map((b) => (
                <tr key={b.id}>
                  <td className="px-4 py-3 font-medium">{b.medicine_name || b.medicine_id}</td>
                  <td className="px-4 py-3 font-mono text-xs">{b.batch_number}</td>
                  <td className="px-4 py-3">{formatDate(b.expiry_date)}</td>
                  <td className="px-4 py-3 font-semibold">{b.available_quantity}</td>
                  <td className="px-4 py-3">{b.reserved_quantity}</td>
                  <td className="px-4 py-3">{formatCurrency(b.selling_price)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "stock" && (
        <div className="card-surface overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-khaki-50 border-b border-stone-200 text-xs text-stone-600">
              <tr>
                <th className="px-4 py-3">Time</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Delta</th>
                <th className="px-4 py-3">Balance After</th>
                <th className="px-4 py-3">Notes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {transactions.map((tx) => (
                <tr key={tx.id}>
                  <td className="px-4 py-3 text-xs text-stone-500">{formatDateTime(tx.created_at)}</td>
                  <td className="px-4 py-3">
                    <StatusBadge status={tx.transaction_type} />
                  </td>
                  <td className="px-4 py-3 font-semibold">
                    {tx.quantity_delta > 0 ? `+${tx.quantity_delta}` : tx.quantity_delta}
                  </td>
                  <td className="px-4 py-3">{tx.balance_after}</td>
                  <td className="px-4 py-3 text-xs text-stone-600">{tx.notes || "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Modal open={batchModalOpen} onClose={() => setBatchModalOpen(false)} title="Add Batch Stock">
        <div className="space-y-3">
          {errorMsg && <div className="text-xs text-rose-600">{errorMsg}</div>}
          <div>
            <label className="block text-xs font-medium mb-1">Medicine</label>
            <select
              className="input-field"
              value={batchForm.medicine_id}
              onChange={(e) => setBatchForm({ ...batchForm, medicine_id: e.target.value })}
            >
              <option value="">Select medicine...</option>
              {medicines.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name} ({m.sku})
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Batch Number</label>
              <input
                className="input-field"
                value={batchForm.batch_number}
                onChange={(e) => setBatchForm({ ...batchForm, batch_number: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Expiry Date</label>
              <input
                type="date"
                className="input-field"
                value={batchForm.expiry_date}
                onChange={(e) => setBatchForm({ ...batchForm, expiry_date: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Quantity</label>
              <input
                type="number"
                className="input-field"
                value={batchForm.purchase_quantity}
                onChange={(e) =>
                  setBatchForm({ ...batchForm, purchase_quantity: Number(e.target.value) })
                }
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Selling Price (INR)</label>
              <input
                className="input-field"
                value={batchForm.selling_price}
                onChange={(e) => setBatchForm({ ...batchForm, selling_price: e.target.value })}
              />
            </div>
          </div>
          <button
            type="button"
            disabled={!batchForm.medicine_id || !batchForm.batch_number || !batchForm.expiry_date}
            onClick={() => addBatchMutation.mutate()}
            className="w-full btn-primary"
          >
            Save Batch Stock
          </button>
        </div>
      </Modal>

      <Modal open={adjustModalOpen} onClose={() => setAdjustModalOpen(false)} title="Adjust Stock">
        <div className="space-y-3">
          {errorMsg && <div className="text-xs text-rose-600">{errorMsg}</div>}
          <div>
            <label className="block text-xs font-medium mb-1">Medicine</label>
            <select
              className="input-field"
              value={adjustForm.medicine_id}
              onChange={(e) => setAdjustForm({ ...adjustForm, medicine_id: e.target.value })}
            >
              <option value="">Select medicine...</option>
              {medicines.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name} (Avail: {m.total_available})
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Type</label>
              <select
                className="input-field"
                value={adjustForm.transaction_type}
                onChange={(e) => setAdjustForm({ ...adjustForm, transaction_type: e.target.value })}
              >
                <option value="stock_in">Stock In</option>
                <option value="stock_out">Stock Out</option>
                <option value="adjustment">Adjustment</option>
                <option value="expired_writeoff">Expired Write-off</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Quantity Delta (+/-)</label>
              <input
                type="number"
                className="input-field"
                value={adjustForm.quantity_delta}
                onChange={(e) =>
                  setAdjustForm({ ...adjustForm, quantity_delta: Number(e.target.value) })
                }
              />
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Notes</label>
            <input
              className="input-field"
              value={adjustForm.notes}
              onChange={(e) => setAdjustForm({ ...adjustForm, notes: e.target.value })}
            />
          </div>
          <button
            type="button"
            disabled={!adjustForm.medicine_id}
            onClick={() => adjustMutation.mutate()}
            className="w-full btn-primary"
          >
            Apply Stock Adjustment
          </button>
        </div>
      </Modal>
    </div>
  );
}
