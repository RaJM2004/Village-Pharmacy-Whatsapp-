import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, CreditCard, Link2, Plus, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { Modal } from "@/components/common/Modal";
import { StatusBadge } from "@/components/common/StatusBadge";
import { useAuth } from "@/context/AuthContext";
import { authService } from "@/services/auth.service";
import { operationsService } from "@/services/operations.service";
import { whatsappService } from "@/services/whatsapp.service";

export function StaffPage() {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    password: "",
    staff_role: "pharmacist",
    pharmacist_registration_number: "",
    is_licensed_pharmacist: true,
  });

  const { data: staff = [] } = useQuery({
    queryKey: ["staff"],
    queryFn: authService.listStaff,
  });

  const addMutation = useMutation({
    mutationFn: () => authService.addStaff(form),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["staff"] });
      setOpen(false);
    },
  });

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-semibold text-ink">Staff Management</h2>
          <p className="text-sm text-stone-500">
            Manage licensed pharmacists, pharmacy staff, and registration credentials.
          </p>
        </div>
        <button type="button" className="btn-primary" onClick={() => setOpen(true)}>
          <Plus className="h-4 w-4" />
          Add Staff Member
        </button>
      </div>

      <div className="card-surface overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-khaki-50 border-b border-stone-200 text-xs text-stone-600">
            <tr>
              <th className="px-4 py-3">Name</th>
              <th className="px-4 py-3">Email</th>
              <th className="px-4 py-3">Role</th>
              <th className="px-4 py-3">Pharmacist Reg. No</th>
              <th className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-stone-100">
            {staff.map((s) => (
              <tr key={s.id}>
                <td className="px-4 py-3 font-medium">{s.user_name || s.user_id}</td>
                <td className="px-4 py-3 text-stone-600">{s.user_email}</td>
                <td className="px-4 py-3 capitalize">{s.staff_role.replace("_", " ")}</td>
                <td className="px-4 py-3 font-mono text-xs">
                  {s.pharmacist_registration_number || "-"}
                </td>
                <td className="px-4 py-3">
                  <StatusBadge status={s.is_active ? "Active" : "Inactive"} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Add Pharmacy Staff">
        <div className="space-y-3">
          <input
            className="input-field"
            placeholder="Full Name"
            value={form.full_name}
            onChange={(e) => setForm({ ...form, full_name: e.target.value })}
          />
          <input
            type="email"
            className="input-field"
            placeholder="Email"
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
          />
          <input
            type="password"
            className="input-field"
            placeholder="Password (min 8 chars)"
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
          />
          <select
            className="input-field"
            value={form.staff_role}
            onChange={(e) =>
              setForm({
                ...form,
                staff_role: e.target.value,
                is_licensed_pharmacist: e.target.value === "pharmacist",
              })
            }
          >
            <option value="pharmacist">Licensed Pharmacist</option>
            <option value="pharmacy_staff">Pharmacy Staff</option>
            <option value="delivery_partner">Delivery Partner</option>
          </select>
          {form.staff_role === "pharmacist" && (
            <input
              className="input-field"
              placeholder="Pharmacist Registration Number (e.g. KSPC-54921)"
              value={form.pharmacist_registration_number}
              onChange={(e) =>
                setForm({ ...form, pharmacist_registration_number: e.target.value })
              }
            />
          )}
          <button
            type="button"
            className="w-full btn-primary"
            disabled={!form.full_name || !form.email || form.password.length < 8}
            onClick={() => addMutation.mutate()}
          >
            Create Staff Account
          </button>
        </div>
      </Modal>
    </div>
  );
}

export function SettingsPage() {
  const queryClient = useQueryClient();
  const { pharmacy, refreshProfile } = useAuth();
  const [name, setName] = useState(pharmacy?.name || "");
  const [phone, setPhone] = useState(pharmacy?.phone || "");
  const [gstin, setGstin] = useState(pharmacy?.gstin || "");
  const [saved, setSaved] = useState(false);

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

  const { data: waAccount } = useQuery({
    queryKey: ["whatsapp-account"],
    queryFn: whatsappService.getAccount,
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

  const saveMutation = useMutation({
    mutationFn: () => authService.updateCurrentPharmacy({ name, phone, gstin }),
    onSuccess: async () => {
      await refreshProfile();
      setSaved(true);
    },
  });

  const saveGatewayMutation = useMutation({
    mutationFn: () => operationsService.savePaymentGateway(gwForm),
    onSuccess: () => {
      setGwForm((prev) => ({ ...prev, key_id: "", key_secret: "", webhook_secret: "" }));
      queryClient.invalidateQueries({ queryKey: ["payment-gateway"] });
    },
  });

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h2 className="text-xl font-semibold text-ink">Pharmacy &amp; Owner Integration Settings</h2>
        <p className="text-sm text-stone-500">
          Configure pharmacy compliance details, owner WhatsApp Business account, and payment gateway.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="card-surface p-5 space-y-4">
          <h3 className="text-sm font-semibold text-ink">Pharmacy Profile &amp; Licensing</h3>
          <div>
            <label className="block text-xs font-medium mb-1">Pharmacy Name</label>
            <input className="input-field" value={name} onChange={(e) => setName(e.target.value)} />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Contact Phone</label>
            <input className="input-field" value={phone} onChange={(e) => setPhone(e.target.value)} />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">GSTIN</label>
            <input className="input-field" value={gstin} onChange={(e) => setGstin(e.target.value)} />
          </div>
          <button type="button" className="btn-primary" onClick={() => saveMutation.mutate()}>
            Save Pharmacy Profile
          </button>
          {saved && <p className="text-xs text-sage-700">Pharmacy settings updated.</p>}

          <div className="pt-4 border-t border-stone-200 flex items-center justify-between">
            <div>
              <div className="text-xs font-semibold text-ink">Owner WhatsApp Cloud API</div>
              <div className="text-xs text-stone-500">
                {waAccount?.connected
                  ? `Connected: ${waAccount.display_phone_number}`
                  : "Not connected yet"}
              </div>
            </div>
            <Link to="/whatsapp" className="btn-secondary text-xs py-1.5 px-3">
              <Link2 className="h-3.5 w-3.5" />
              Configure WhatsApp
            </Link>
          </div>
        </div>

        <div className="card-surface p-5 space-y-3.5">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-ink flex items-center gap-1.5">
              <CreditCard className="h-4 w-4 text-sage-700" />
              Owner Payment Gateway Setup
            </h3>
            <span className="text-[11px] text-sage-700 flex items-center gap-1">
              <ShieldCheck className="h-3.5 w-3.5" />
              Encrypted
            </span>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium mb-1">Provider</label>
              <select
                className="input-field"
                value={gwForm.provider}
                onChange={(e) => setGwForm({ ...gwForm, provider: e.target.value })}
              >
                <option value="razorpay">Razorpay (UPI / Links / Cards)</option>
                <option value="cashfree">Cashfree</option>
                <option value="upi_direct">Direct Merchant UPI</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Environment Mode</label>
              <select
                className="input-field"
                value={gwForm.mode}
                onChange={(e) => setGwForm({ ...gwForm, mode: e.target.value })}
              >
                <option value="test">Test / Sandbox</option>
                <option value="live">Live Production</option>
              </select>
            </div>
          </div>

          {gwForm.provider !== "upi_direct" ? (
            <>
              <div>
                <label className="block text-xs font-medium mb-1">
                  Key ID{" "}
                  {gateway?.masked_key_id && (
                    <span className="text-sage-700 font-mono">({gateway.masked_key_id})</span>
                  )}
                </label>
                <input
                  className="input-field font-mono text-xs"
                  placeholder={gateway?.masked_key_id ? "Leave blank to keep saved Key ID" : "rzp_live_..."}
                  value={gwForm.key_id}
                  onChange={(e) => setGwForm({ ...gwForm, key_id: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">
                  Key Secret {gateway?.has_key_secret && <span className="text-sage-700">(Saved)</span>}
                </label>
                <input
                  type="password"
                  className="input-field font-mono text-xs"
                  placeholder={gateway?.has_key_secret ? "Leave blank to keep saved secret" : "Enter Key Secret"}
                  value={gwForm.key_secret}
                  onChange={(e) => setGwForm({ ...gwForm, key_secret: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">
                  Webhook Secret{" "}
                  {gateway?.has_webhook_secret && <span className="text-sage-700">(Saved)</span>}
                </label>
                <input
                  type="password"
                  className="input-field font-mono text-xs"
                  placeholder={gateway?.has_webhook_secret ? "Leave blank to keep saved secret" : "Webhook Secret"}
                  value={gwForm.webhook_secret}
                  onChange={(e) => setGwForm({ ...gwForm, webhook_secret: e.target.value })}
                />
              </div>
            </>
          ) : (
            <div>
              <label className="block text-xs font-medium mb-1">Merchant UPI ID / VPA</label>
              <input
                className="input-field font-mono text-xs"
                placeholder="pharmacyname@okicici"
                value={gwForm.upi_vpa}
                onChange={(e) => setGwForm({ ...gwForm, upi_vpa: e.target.value })}
              />
            </div>
          )}

          <label className="flex items-center gap-2 text-xs text-stone-700">
            <input
              type="checkbox"
              checked={gwForm.cod_enabled}
              onChange={(e) => setGwForm({ ...gwForm, cod_enabled: e.target.checked })}
            />
            Allow Cash on Delivery (COD)
          </label>

          <div className="text-[11px] text-stone-500 bg-khaki-50 rounded-lg p-2.5 border border-khaki-200">
            Webhook URL: <code className="text-ink">{gateway?.webhook_url || "http://localhost:8000/api/v1/payments/webhook/razorpay"}</code>
          </div>

          <button
            type="button"
            className="btn-primary"
            disabled={saveGatewayMutation.isPending}
            onClick={() => saveGatewayMutation.mutate()}
          >
            {saveGatewayMutation.isPending ? "Saving..." : "Save & Connect Payment Gateway"}
          </button>

          {saveGatewayMutation.isSuccess && (
            <p className="text-xs text-sage-700 flex items-center gap-1">
              <CheckCircle2 className="h-4 w-4" />
              Payment gateway configuration saved.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
