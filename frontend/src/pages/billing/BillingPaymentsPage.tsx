import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CreditCard, Download, Settings2 } from "lucide-react";
import { Modal } from "@/components/common/Modal";
import { StatusBadge } from "@/components/common/StatusBadge";
import { operationsService } from "@/services/operations.service";
import { orderService } from "@/services/order.service";
import { formatCurrency, formatDateTime } from "@/utils/format";

export function BillingPage() {
  const { data: invoices = [] } = useQuery({
    queryKey: ["invoices"],
    queryFn: operationsService.listInvoices,
  });

  const handleDownloadPdf = async (invoiceId: string, invoiceNumber: string) => {
    const token = localStorage.getItem("v1_access_token");
    const pharmacyId = localStorage.getItem("v1_pharmacy_id");
    const resp = await fetch(operationsService.getInvoicePdfUrl(invoiceId), {
      headers: {
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(pharmacyId ? { "X-Pharmacy-ID": pharmacyId } : {}),
      },
    });
    if (!resp.ok) return;
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${invoiceNumber}.pdf`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-semibold text-ink">Billing &amp; Invoices</h2>
        <p className="text-sm text-stone-500">
          Deterministic GST invoices &amp; estimates generated from verified catalogue and FEFO batch data.
        </p>
      </div>

      <div className="card-surface overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-khaki-50 border-b border-stone-200 text-xs text-stone-600">
            <tr>
              <th className="px-4 py-3">Invoice #</th>
              <th className="px-4 py-3">Type</th>
              <th className="px-4 py-3">Subtotal</th>
              <th className="px-4 py-3">GST</th>
              <th className="px-4 py-3">Total</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">PDF</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-stone-100">
            {invoices.map((inv) => (
              <tr key={inv.id}>
                <td className="px-4 py-3 font-mono text-xs font-semibold">{inv.invoice_number}</td>
                <td className="px-4 py-3 text-xs">{inv.is_estimate ? "Estimate" : "Tax Invoice"}</td>
                <td className="px-4 py-3">{formatCurrency(inv.subtotal_amount)}</td>
                <td className="px-4 py-3">{formatCurrency(inv.gst_amount)}</td>
                <td className="px-4 py-3 font-semibold">{formatCurrency(inv.total_amount)}</td>
                <td className="px-4 py-3">
                  <StatusBadge status={inv.payment_status} />
                </td>
                <td className="px-4 py-3">
                  <button
                    type="button"
                    onClick={() => handleDownloadPdf(inv.id, inv.invoice_number)}
                    className="btn-secondary text-xs py-1 px-2.5"
                  >
                    <Download className="h-3.5 w-3.5" />
                    PDF
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function PaymentsPage() {
  const queryClient = useQueryClient();
  const [selectedOrderId, setSelectedOrderId] = useState("");
  const [method, setMethod] = useState("upi");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [gwOpen, setGwOpen] = useState(false);

  const [gwForm, setGwForm] = useState({
    provider: "razorpay",
    mode: "test",
    key_id: "",
    key_secret: "",
    webhook_secret: "",
    upi_vpa: "",
    cod_enabled: true,
    is_active: true,
  });

  const { data: gateway } = useQuery({
    queryKey: ["payment-gateway"],
    queryFn: operationsService.getPaymentGateway,
  });

  useEffect(() => {
    if (gateway) {
      setGwForm((prev) => ({
        ...prev,
        provider: gateway.provider,
        mode: gateway.mode,
        upi_vpa: gateway.upi_vpa || "",
        cod_enabled: gateway.cod_enabled,
        is_active: gateway.is_active,
      }));
    }
  }, [gateway]);

  const { data: payments = [] } = useQuery({
    queryKey: ["payments"],
    queryFn: operationsService.listPayments,
  });
  const { data: orders = [] } = useQuery({
    queryKey: ["orders"],
    queryFn: () => orderService.listOrders(),
  });

  const initiateMutation = useMutation({
    mutationFn: () => operationsService.initiatePayment(selectedOrderId, method),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["payments"] });
      setErrorMsg(null);
    },
    onError: (err) => setErrorMsg(err instanceof Error ? err.message : "Payment initiation failed"),
  });

  const saveGatewayMutation = useMutation({
    mutationFn: () => operationsService.savePaymentGateway(gwForm),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["payment-gateway"] });
      setGwForm((prev) => ({ ...prev, key_id: "", key_secret: "", webhook_secret: "" }));
      setGwOpen(false);
    },
  });

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold text-ink">Payments &amp; Settlements</h2>
          <p className="text-sm text-stone-500">
            Connect the owner&apos;s payment gateway and collect UPI, payment links, or COD settlements.
          </p>
        </div>

        <button type="button" className="btn-primary" onClick={() => setGwOpen(true)}>
          <Settings2 className="h-4 w-4" />
          {gateway?.connected
            ? `Gateway: ${gateway.provider.toUpperCase()} (${gateway.mode})`
            : "Connect Payment Gateway"}
        </button>
      </div>

      <div className="card-surface p-3.5 flex flex-wrap items-center justify-between gap-3 bg-khaki-50/60">
        <div className="flex items-center gap-2.5 text-xs">
          <CreditCard className="h-4 w-4 text-sage-700" />
          <span>
            {gateway?.connected
              ? `Active merchant gateway: ${gateway.provider} (${gateway.mode}) ${
                  gateway.masked_key_id ? `• Key ${gateway.masked_key_id}` : ""
                } ${gateway.upi_vpa ? `• UPI ${gateway.upi_vpa}` : ""}`
              : "No owner payment gateway connected yet (running in sandbox fallback mode)."}
          </span>
        </div>
        <button type="button" className="btn-secondary text-xs py-1 px-2.5" onClick={() => setGwOpen(true)}>
          Configure Keys
        </button>
      </div>

      {errorMsg && (
        <div className="rounded-lg bg-rose-50 border border-rose-200 px-4 py-2.5 text-xs text-rose-700">
          {errorMsg}
        </div>
      )}

      <div className="card-surface p-4 flex flex-wrap items-center gap-3">
        <select
          className="input-field max-w-xs"
          value={selectedOrderId}
          onChange={(e) => setSelectedOrderId(e.target.value)}
        >
          <option value="">Select order to collect payment...</option>
          {orders.map((o) => (
            <option key={o.id} value={o.id}>
              {o.order_number} ({formatCurrency(o.total_amount)})
            </option>
          ))}
        </select>
        <select
          className="input-field max-w-[160px]"
          value={method}
          onChange={(e) => setMethod(e.target.value)}
        >
          <option value="upi">UPI</option>
          <option value="payment_link">Payment Link</option>
          <option value="cod">Cash on Delivery</option>
        </select>
        <button
          type="button"
          className="btn-primary"
          disabled={!selectedOrderId}
          onClick={() => initiateMutation.mutate()}
        >
          Initiate Payment
        </button>
      </div>

      <div className="card-surface overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-khaki-50 border-b border-stone-200 text-xs text-stone-600">
            <tr>
              <th className="px-4 py-3">Date</th>
              <th className="px-4 py-3">Provider</th>
              <th className="px-4 py-3">Method</th>
              <th className="px-4 py-3">Amount</th>
              <th className="px-4 py-3">Payment Link</th>
              <th className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-stone-100">
            {payments.map((p) => (
              <tr key={p.id}>
                <td className="px-4 py-3 text-xs text-stone-500">{formatDateTime(p.created_at)}</td>
                <td className="px-4 py-3 text-xs capitalize">{p.provider}</td>
                <td className="px-4 py-3 uppercase text-xs">{p.payment_method}</td>
                <td className="px-4 py-3 font-semibold">{formatCurrency(p.amount)}</td>
                <td className="px-4 py-3 text-xs">
                  {p.payment_link_url ? (
                    <a
                      href={p.payment_link_url}
                      target="_blank"
                      rel="noreferrer"
                      className="text-sage-700 underline"
                    >
                      Open Link
                    </a>
                  ) : (
                    "-"
                  )}
                </td>
                <td className="px-4 py-3">
                  <StatusBadge status={p.status} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal open={gwOpen} onClose={() => setGwOpen(false)} title="Connect Owner Payment Gateway">
        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <select
              className="input-field"
              value={gwForm.provider}
              onChange={(e) => setGwForm({ ...gwForm, provider: e.target.value })}
            >
              <option value="razorpay">Razorpay</option>
              <option value="cashfree">Cashfree</option>
              <option value="upi_direct">Direct Merchant UPI</option>
            </select>
            <select
              className="input-field"
              value={gwForm.mode}
              onChange={(e) => setGwForm({ ...gwForm, mode: e.target.value })}
            >
              <option value="test">Test Mode</option>
              <option value="live">Live Mode</option>
            </select>
          </div>
          {gwForm.provider !== "upi_direct" ? (
            <>
              <input
                className="input-field font-mono text-xs"
                placeholder={gateway?.masked_key_id ? `Key ID (${gateway.masked_key_id})` : "Razorpay Key ID"}
                value={gwForm.key_id}
                onChange={(e) => setGwForm({ ...gwForm, key_id: e.target.value })}
              />
              <input
                type="password"
                className="input-field font-mono text-xs"
                placeholder={gateway?.has_key_secret ? "Key Secret (leave blank to keep saved)" : "Key Secret"}
                value={gwForm.key_secret}
                onChange={(e) => setGwForm({ ...gwForm, key_secret: e.target.value })}
              />
              <input
                type="password"
                className="input-field font-mono text-xs"
                placeholder={gateway?.has_webhook_secret ? "Webhook Secret (leave blank to keep)" : "Webhook Secret"}
                value={gwForm.webhook_secret}
                onChange={(e) => setGwForm({ ...gwForm, webhook_secret: e.target.value })}
              />
            </>
          ) : (
            <input
              className="input-field font-mono text-xs"
              placeholder="Merchant UPI ID (e.g. villagepharmacy@okicici)"
              value={gwForm.upi_vpa}
              onChange={(e) => setGwForm({ ...gwForm, upi_vpa: e.target.value })}
            />
          )}
          <label className="flex items-center gap-2 text-xs text-stone-700">
            <input
              type="checkbox"
              checked={gwForm.cod_enabled}
              onChange={(e) => setGwForm({ ...gwForm, cod_enabled: e.target.checked })}
            />
            Enable Cash on Delivery (COD)
          </label>
          <button
            type="button"
            className="w-full btn-primary"
            disabled={saveGatewayMutation.isPending}
            onClick={() => saveGatewayMutation.mutate()}
          >
            {saveGatewayMutation.isPending ? "Saving..." : "Save Gateway Configuration"}
          </button>
        </div>
      </Modal>
    </div>
  );
}
