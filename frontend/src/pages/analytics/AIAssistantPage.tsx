import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Bot, Send, ShieldAlert } from "lucide-react";
import { operationsService } from "@/services/operations.service";
import type { AIChatResponse } from "@/types";
import { formatCurrency } from "@/utils/format";

export function AIAssistantPage() {
  const [prompt, setPrompt] = useState("");
  const [history, setHistory] = useState<Array<{ user: string; ai: AIChatResponse }>>([]);

  const chatMutation = useMutation({
    mutationFn: (msg: string) => operationsService.chatWithAI({ message: msg }),
    onSuccess: (res, vars) => {
      setHistory((prev) => [...prev, { user: vars, ai: res }]);
      setPrompt("");
    },
  });

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-semibold text-ink">AI Pharmacy Assistant (LangGraph)</h2>
        <p className="text-sm text-stone-500">
          Test medicine extraction, actual catalogue matching, FEFO stock check, and deterministic billing estimates.
        </p>
      </div>

      <div className="rounded-xl border border-khaki-300 bg-khaki-50 px-4 py-3 flex items-start gap-2.5 text-xs text-stone-700">
        <ShieldAlert className="h-4 w-4 text-khaki-600 shrink-0 mt-0.5" />
        <div>
          <strong>Compliance Guardrail:</strong> The AI never diagnoses, recommends treatment, approves
          prescriptions, substitutes medicines automatically, or invents prices. All prices come strictly
          from PostgreSQL catalogue records.
        </div>
      </div>

      <div className="card-surface p-4 space-y-4">
        <div className="space-y-4 max-h-[420px] overflow-y-auto">
          {history.length === 0 && (
            <div className="text-center py-10 text-xs text-stone-500">
              Try asking: <em>"I need 2 Dolo 650 and 1 Augmentin 625"</em> or{" "}
              <em>"What are your shop timings?"</em>
            </div>
          )}
          {history.map((item, idx) => (
            <div key={idx} className="space-y-2">
              <div className="ml-auto max-w-md rounded-xl bg-sage-600 text-white px-4 py-2.5 text-sm">
                {item.user}
              </div>
              <div className="max-w-2xl rounded-xl bg-sage-50 border border-sage-200 p-4 space-y-2 text-sm">
                <div className="flex items-center gap-2 text-xs font-semibold text-sage-800">
                  <Bot className="h-4 w-4" />
                  Intent: {item.ai.intent}
                  {item.ai.requires_prescription && (
                    <span className="rounded-full bg-amber-100 text-amber-800 px-2 py-0.5">
                      Pharmacist Verification Required
                    </span>
                  )}
                </div>
                <p className="whitespace-pre-wrap text-ink text-xs leading-relaxed">
                  {item.ai.reply_text}
                </p>
                {item.ai.estimated_bill && (
                  <div className="rounded-lg bg-white border border-stone-200 p-3 text-xs">
                    <div className="font-semibold mb-1">Deterministic Estimate</div>
                    <div className="flex justify-between text-stone-600">
                      <span>Subtotal</span>
                      <span>{formatCurrency(item.ai.estimated_bill.subtotal_amount)}</span>
                    </div>
                    <div className="flex justify-between text-stone-600">
                      <span>GST</span>
                      <span>{formatCurrency(item.ai.estimated_bill.tax_amount)}</span>
                    </div>
                    <div className="flex justify-between font-semibold text-ink border-t border-stone-100 mt-1 pt-1">
                      <span>Total</span>
                      <span>{formatCurrency(item.ai.estimated_bill.total_amount)}</span>
                    </div>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>

        <div className="flex gap-2 pt-2 border-t border-stone-200">
          <input
            className="input-field"
            placeholder="Type a customer medicine request..."
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && prompt.trim()) chatMutation.mutate(prompt.trim());
            }}
          />
          <button
            type="button"
            className="btn-primary"
            disabled={!prompt.trim() || chatMutation.isPending}
            onClick={() => chatMutation.mutate(prompt.trim())}
          >
            <Send className="h-4 w-4" />
            Send
          </button>
        </div>
      </div>
    </div>
  );
}
