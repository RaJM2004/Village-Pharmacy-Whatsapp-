import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Copy, Link2, MessageSquare, Send, ShieldCheck, Wifi } from "lucide-react";
import { whatsappService } from "@/services/whatsapp.service";
import { formatDateTime } from "@/utils/format";

export function WhatsAppPage() {
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<"conversations" | "connect" | "templates">("conversations");
  const [selectedConvId, setSelectedConvId] = useState<string>("");
  const [messageText, setMessageText] = useState("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [copiedField, setCopiedField] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<{ ok: boolean; message?: string; mode?: string } | null>(null);

  const [waForm, setWaForm] = useState({
    display_phone_number: "",
    phone_number_id: "",
    business_account_id: "",
    access_token: "",
    app_secret: "",
    verify_token: "",
    is_active: true,
  });

  const [tplForm, setTplForm] = useState({ name: "", category: "UTILITY", body_text: "" });

  const { data: account } = useQuery({
    queryKey: ["whatsapp-account"],
    queryFn: whatsappService.getAccount,
  });

  useEffect(() => {
    if (account) {
      setWaForm((prev) => ({
        ...prev,
        display_phone_number: account.display_phone_number || "",
        phone_number_id: account.phone_number_id || "",
        business_account_id: account.business_account_id || "",
        verify_token: account.verify_token || "",
        is_active: account.is_active,
      }));
    }
  }, [account]);

  const { data: conversations = [] } = useQuery({
    queryKey: ["whatsapp-conversations"],
    queryFn: whatsappService.listConversations,
  });

  const { data: templates = [] } = useQuery({
    queryKey: ["whatsapp-templates"],
    queryFn: whatsappService.listTemplates,
  });

  const selectedConv = conversations.find((c) => c.id === selectedConvId) || conversations[0];

  const { data: messages = [] } = useQuery({
    queryKey: ["whatsapp-messages", selectedConv?.id],
    queryFn: () => whatsappService.listMessages(selectedConv!.id),
    enabled: Boolean(selectedConv?.id),
  });

  const connectMutation = useMutation({
    mutationFn: () => whatsappService.connectAccount(waForm),
    onSuccess: () => {
      setErrorMsg(null);
      setWaForm((prev) => ({ ...prev, access_token: "", app_secret: "" }));
      queryClient.invalidateQueries({ queryKey: ["whatsapp-account"] });
    },
    onError: (err) => setErrorMsg(err instanceof Error ? err.message : "Failed to save WhatsApp account"),
  });

  const testMutation = useMutation({
    mutationFn: whatsappService.testAccount,
    onSuccess: (res) => setTestResult(res),
    onError: (err) =>
      setTestResult({ ok: false, message: err instanceof Error ? err.message : "Connection check failed" }),
  });

  const sendMutation = useMutation({
    mutationFn: () =>
      whatsappService.sendMessage({
        customer_id: selectedConv!.customer_id,
        message_type: "text",
        content: messageText,
      }),
    onSuccess: () => {
      setMessageText("");
      setErrorMsg(null);
      queryClient.invalidateQueries({ queryKey: ["whatsapp-messages", selectedConv?.id] });
    },
    onError: (err) => setErrorMsg(err instanceof Error ? err.message : "Failed to send"),
  });

  const createTplMutation = useMutation({
    mutationFn: () => whatsappService.createTemplate(tplForm),
    onSuccess: () => {
      setTplForm({ name: "", category: "UTILITY", body_text: "" });
      queryClient.invalidateQueries({ queryKey: ["whatsapp-templates"] });
    },
  });

  const copyText = (label: string, val: string) => {
    navigator.clipboard.writeText(val);
    setCopiedField(label);
    setTimeout(() => setCopiedField(null), 1800);
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold text-ink">WhatsApp Business Cloud API</h2>
          <p className="text-sm text-stone-500">
            Connect the pharmacy owner&apos;s WhatsApp Business number, manage templates, and handle customer orders.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium border ${account?.connected
                ? "bg-sage-50 text-sage-800 border-sage-200"
                : "bg-khaki-100 text-khaki-800 border-khaki-200"
              }`}
          >
            <Wifi className="h-3.5 w-3.5" />
            {account?.connected
              ? `Connected: ${account.display_phone_number}`
              : "Not Connected (Local Dev Mode)"}
          </span>
          <button
            type="button"
            onClick={() => setTab("connect")}
            className="btn-primary text-xs py-1.5"
          >
            <Link2 className="h-3.5 w-3.5" />
            {account?.connected ? "Manage WhatsApp Connection" : "Connect Owner WhatsApp"}
          </button>
        </div>
      </div>

      <div className="flex gap-2 border-b border-stone-200 pb-2">
        <button
          type="button"
          onClick={() => setTab("conversations")}
          className={`px-3 py-1.5 rounded-lg text-xs font-medium ${tab === "conversations" ? "bg-sage-600 text-white" : "bg-white text-stone-600 border border-stone-200"
            }`}
        >
          <MessageSquare className="h-3.5 w-3.5 inline mr-1" />
          Customer Conversations ({conversations.length})
        </button>
        <button
          type="button"
          onClick={() => setTab("connect")}
          className={`px-3 py-1.5 rounded-lg text-xs font-medium ${tab === "connect" ? "bg-sage-600 text-white" : "bg-white text-stone-600 border border-stone-200"
            }`}
        >
          <Link2 className="h-3.5 w-3.5 inline mr-1" />
          Connect Business Number
        </button>
        <button
          type="button"
          onClick={() => setTab("templates")}
          className={`px-3 py-1.5 rounded-lg text-xs font-medium ${tab === "templates" ? "bg-sage-600 text-white" : "bg-white text-stone-600 border border-stone-200"
            }`}
        >
          Approved Templates ({templates.length})
        </button>
      </div>

      {errorMsg && (
        <div className="rounded-lg bg-rose-50 border border-rose-200 px-4 py-2 text-xs text-rose-700">
          {errorMsg}
        </div>
      )}

      {tab === "connect" && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <div className="card-surface p-5 lg:col-span-2 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-ink">Meta WhatsApp Business Cloud Credentials</h3>
              <span className="text-[11px] text-sage-700 flex items-center gap-1">
                <ShieldCheck className="h-3.5 w-3.5" />
                Tokens encrypted at rest
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium mb-1">Owner WhatsApp Number (Display)</label>
                <input
                  className="input-field"
                  placeholder="+91 98450 12345"
                  value={waForm.display_phone_number}
                  onChange={(e) => setWaForm({ ...waForm, display_phone_number: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Phone Number ID (from Meta App)</label>
                <input
                  className="input-field font-mono text-xs"
                  placeholder="e.g. 105928374651234"
                  value={waForm.phone_number_id}
                  onChange={(e) => setWaForm({ ...waForm, phone_number_id: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">WhatsApp Business Account ID (WABA)</label>
                <input
                  className="input-field font-mono text-xs"
                  placeholder="e.g. 209384756102938"
                  value={waForm.business_account_id}
                  onChange={(e) => setWaForm({ ...waForm, business_account_id: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Webhook Verify Token</label>
                <input
                  className="input-field font-mono text-xs"
                  placeholder="village_one_verify_token"
                  value={waForm.verify_token}
                  onChange={(e) => setWaForm({ ...waForm, verify_token: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">
                  Permanent System Access Token{" "}
                  {account?.has_access_token && <span className="text-sage-700">(Saved)</span>}
                </label>
                <input
                  type="password"
                  className="input-field font-mono text-xs"
                  placeholder={account?.has_access_token ? "Leave blank to keep existing token" : "EAAG..."}
                  value={waForm.access_token}
                  onChange={(e) => setWaForm({ ...waForm, access_token: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">
                  Meta App Secret (Webhook Signature){" "}
                  {account?.has_app_secret && <span className="text-sage-700">(Saved)</span>}
                </label>
                <input
                  type="password"
                  className="input-field font-mono text-xs"
                  placeholder={account?.has_app_secret ? "Leave blank to keep existing secret" : "App Secret"}
                  value={waForm.app_secret}
                  onChange={(e) => setWaForm({ ...waForm, app_secret: e.target.value })}
                />
              </div>
            </div>

            <label className="inline-flex items-center gap-2 text-xs text-stone-700">
              <input
                type="checkbox"
                checked={waForm.is_active}
                onChange={(e) => setWaForm({ ...waForm, is_active: e.target.checked })}
              />
              Enable live WhatsApp AI ordering for this pharmacy
            </label>

            <div className="flex flex-wrap gap-2 pt-1">
              <button
                type="button"
                className="btn-primary"
                disabled={
                  !waForm.display_phone_number ||
                  !waForm.phone_number_id ||
                  !waForm.business_account_id ||
                  connectMutation.isPending
                }
                onClick={() => connectMutation.mutate()}
              >
                {connectMutation.isPending ? "Saving..." : "Save & Connect WhatsApp"}
              </button>
              <button
                type="button"
                className="btn-secondary"
                disabled={testMutation.isPending}
                onClick={() => testMutation.mutate()}
              >
                {testMutation.isPending ? "Testing..." : "Test Meta Connection"}
              </button>
            </div>

            {connectMutation.isSuccess && (
              <div className="flex items-center gap-1.5 text-xs text-sage-700 font-medium">
                <CheckCircle2 className="h-4 w-4" />
                WhatsApp Business Account linked to this pharmacy.
              </div>
            )}

            {testResult && (
              <div
                className={`rounded-lg px-3.5 py-2 text-xs border ${testResult.ok
                    ? "bg-sage-50 border-sage-200 text-sage-800"
                    : "bg-khaki-50 border-khaki-200 text-stone-700"
                  }`}
              >
                {testResult.ok
                  ? `Connected (${testResult.mode}): ${JSON.stringify(testResult.details)}`
                  : `${testResult.mode || "info"}: ${testResult.message}`}
              </div>
            )}
          </div>

          <div className="card-surface p-5 space-y-4">
            <h3 className="text-sm font-semibold text-ink">Meta Webhook Setup Guide</h3>
            <p className="text-xs text-stone-600">
              In your Meta Developer Dashboard → WhatsApp → Configuration, paste this Callback URL and Verify Token:
            </p>
            <div>
              <div className="text-[11px] font-medium text-stone-500 mb-1">Callback URL</div>
              <div className="flex items-center gap-1.5">
                <input
                  readOnly
                  className="input-field font-mono text-[11px] bg-khaki-50"
                  value={account?.webhook_url || "http://localhost:8000/api/v1/whatsapp/webhook"}
                />
                <button
                  type="button"
                  onClick={() =>
                    copyText("url", account?.webhook_url || "http://localhost:8000/api/v1/whatsapp/webhook")
                  }
                  className="btn-secondary px-2.5 py-2"
                >
                  <Copy className="h-3.5 w-3.5" />
                </button>
              </div>
              {copiedField === "url" && <span className="text-[11px] text-sage-700">Copied URL!</span>}
            </div>
            <div>
              <div className="text-[11px] font-medium text-stone-500 mb-1">Verify Token</div>
              <div className="flex items-center gap-1.5">
                <input
                  readOnly
                  className="input-field font-mono text-[11px] bg-khaki-50"
                  value={account?.verify_token || "village_one_verify_token"}
                />
                <button
                  type="button"
                  onClick={() =>
                    copyText("token", account?.verify_token || "village_one_verify_token")
                  }
                  className="btn-secondary px-2.5 py-2"
                >
                  <Copy className="h-3.5 w-3.5" />
                </button>
              </div>
              {copiedField === "token" && <span className="text-[11px] text-sage-700">Copied token!</span>}
            </div>
            <div className="text-xs text-stone-600 space-y-1 pt-2 border-t border-stone-100">
              <div className="font-medium text-ink">Subscribe to Webhook Fields:</div>
              <div>• <code>messages</code> (inbound orders &amp; Rx photos)</div>
              <div>• <code>message_status</code> (delivered / read receipts)</div>
            </div>
          </div>
        </div>
      )}

      {tab === "templates" && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <div className="card-surface p-5 space-y-3">
            <h3 className="text-sm font-semibold text-ink">Register Approved Meta Template</h3>
            <input
              className="input-field"
              placeholder="Template Name (e.g. order_confirmed_bill)"
              value={tplForm.name}
              onChange={(e) => setTplForm({ ...tplForm, name: e.target.value })}
            />
            <select
              className="input-field"
              value={tplForm.category}
              onChange={(e) => setTplForm({ ...tplForm, category: e.target.value })}
            >
              <option value="UTILITY">UTILITY</option>
              <option value="MARKETING">MARKETING</option>
              <option value="AUTHENTICATION">AUTHENTICATION</option>
            </select>
            <textarea
              rows={3}
              className="input-field"
              placeholder="Template body (e.g. Your Village One order {{1}} is confirmed. Total: INR {{2}})"
              value={tplForm.body_text}
              onChange={(e) => setTplForm({ ...tplForm, body_text: e.target.value })}
            />
            <button
              type="button"
              className="btn-primary"
              disabled={!tplForm.name || !tplForm.body_text}
              onClick={() => createTplMutation.mutate()}
            >
              Save Template
            </button>
          </div>

          <div className="card-surface p-5 space-y-2.5">
            <h3 className="text-sm font-semibold text-ink">Pharmacy Templates ({templates.length})</h3>
            {templates.length === 0 ? (
              <p className="text-xs text-stone-500">No templates registered yet.</p>
            ) : (
              templates.map((t) => (
                <div key={t.id} className="rounded-lg border border-stone-200 p-3 text-xs">
                  <div className="flex justify-between font-semibold text-ink">
                    <span>{t.name}</span>
                    <span className="text-sage-700">{t.category}</span>
                  </div>
                  <p className="text-stone-600 mt-1">{t.body_text}</p>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {tab === "conversations" && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 h-[540px]">
          <div className="card-surface overflow-y-auto divide-y divide-stone-100">
            <div className="p-3 bg-khaki-50 text-xs font-semibold text-stone-700">
              Conversations ({conversations.length})
            </div>
            {conversations.length === 0 && (
              <div className="p-4 text-xs text-stone-500">
                No WhatsApp threads yet. Connect your business number or send a test webhook to start receiving orders.
              </div>
            )}
            {conversations.map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => setSelectedConvId(c.id)}
                className={`w-full text-left p-3.5 hover:bg-sage-50 transition-colors ${selectedConv?.id === c.id ? "bg-sage-50 border-l-4 border-sage-600" : ""
                  }`}
              >
                <div className="text-sm font-medium text-ink">{c.customer_name}</div>
                <div className="text-xs text-stone-500">{c.customer_phone}</div>
              </button>
            ))}
          </div>

          <div className="card-surface lg:col-span-2 flex flex-col">
            <div className="p-3.5 border-b border-stone-200 bg-khaki-50/60">
              <div className="text-sm font-semibold text-ink">
                {selectedConv ? selectedConv.customer_name : "Select a conversation"}
              </div>
              <div className="text-xs text-stone-500">{selectedConv?.customer_phone}</div>
            </div>

            <div className="flex-1 overflow-y-auto p-4 space-y-3">
              {messages.map((m) => (
                <div
                  key={m.id}
                  className={`max-w-[78%] rounded-xl px-3.5 py-2.5 text-xs ${m.direction === "outbound"
                      ? "ml-auto bg-sage-600 text-white"
                      : "bg-khaki-100 text-ink"
                    }`}
                >
                  <p className="whitespace-pre-wrap">{m.content}</p>
                  <div
                    className={`mt-1 text-[10px] ${m.direction === "outbound" ? "text-sage-100" : "text-stone-500"
                      }`}
                  >
                    {formatDateTime(m.created_at)} • {m.delivery_status}
                  </div>
                </div>
              ))}
            </div>

            {selectedConv && (
              <div className="p-3 border-t border-stone-200 flex gap-2">
                <input
                  className="input-field"
                  placeholder="Type a WhatsApp reply..."
                  value={messageText}
                  onChange={(e) => setMessageText(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && messageText.trim()) sendMutation.mutate();
                  }}
                />
                <button
                  type="button"
                  className="btn-primary"
                  disabled={!messageText.trim() || sendMutation.isPending}
                  onClick={() => sendMutation.mutate()}
                >
                  <Send className="h-4 w-4" />
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
