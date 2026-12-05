import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Upload } from "lucide-react";
import { Modal } from "@/components/common/Modal";
import { StatusBadge } from "@/components/common/StatusBadge";
import { operationsService } from "@/services/operations.service";
import { orderService } from "@/services/order.service";
import { prescriptionService } from "@/services/prescription.service";
import { formatDateTime } from "@/utils/format";

export function PrescriptionsPage() {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [customerId, setCustomerId] = useState("");
  const [orderId, setOrderId] = useState("");
  const [ocrHint, setOcrHint] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const { data: prescriptions = [] } = useQuery({
    queryKey: ["prescriptions"],
    queryFn: () => prescriptionService.listPrescriptions(),
  });
  const { data: customers = [] } = useQuery({
    queryKey: ["customers"],
    queryFn: () => operationsService.listCustomers(),
  });
  const { data: orders = [] } = useQuery({
    queryKey: ["orders"],
    queryFn: () => orderService.listOrders(),
  });

  const uploadMutation = useMutation({
    mutationFn: () => {
      const fd = new FormData();
      fd.append("customer_id", customerId);
      if (orderId) fd.append("order_id", orderId);
      if (ocrHint) fd.append("ocr_hint_text", ocrHint);
      if (file) fd.append("file", file);
      return prescriptionService.uploadPrescription(fd);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["prescriptions"] });
      setOpen(false);
      setErrorMsg(null);
    },
    onError: (err) => setErrorMsg(err instanceof Error ? err.message : "Upload failed"),
  });

  const reviewMutation = useMutation({
    mutationFn: ({
      id,
      decision,
    }: {
      id: string;
      decision: "Approved" | "Rejected" | "Additional Information Required";
    }) =>
      prescriptionService.reviewPrescription(id, {
        decision,
        notes: `Pharmacist decision: ${decision}`,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["prescriptions"] });
      queryClient.invalidateQueries({ queryKey: ["orders"] });
      setErrorMsg(null);
    },
    onError: (err) =>
      setErrorMsg(
        err instanceof Error
          ? err.message
          : "Only licensed pharmacists may approve or reject prescriptions"
      ),
  });

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-semibold text-ink">Prescriptions & Pharmacist Review</h2>
          <p className="text-sm text-stone-500">
            OCR extraction assists review; licensed pharmacist verification is strictly mandatory.
          </p>
        </div>
        <button type="button" className="btn-primary" onClick={() => setOpen(true)}>
          <Upload className="h-4 w-4" />
          Upload Prescription
        </button>
      </div>

      {errorMsg && (
        <div className="rounded-lg bg-rose-50 border border-rose-200 px-4 py-2.5 text-xs text-rose-700">
          {errorMsg}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {prescriptions.map((rx) => (
          <div key={rx.id} className="card-surface p-5 space-y-3">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="text-sm font-semibold text-ink">{rx.file_name}</div>
                <div className="text-xs text-stone-500">{formatDateTime(rx.created_at)}</div>
              </div>
              <StatusBadge status={rx.status} />
            </div>

            {rx.ocr_raw_text && (
              <div className="rounded-lg bg-khaki-50 border border-khaki-200 p-3 text-xs text-stone-700">
                <span className="font-semibold">OCR Draft (Unverified):</span> {rx.ocr_raw_text}
              </div>
            )}

            <div className="space-y-1.5">
              {rx.items.map((item) => (
                <div
                  key={item.id}
                  className="flex items-center justify-between text-xs border-b border-stone-100 pb-1.5"
                >
                  <span>
                    {item.extracted_name} {item.extracted_strength || ""} (Qty:{" "}
                    {item.extracted_quantity ?? 1})
                  </span>
                  <span className={item.is_uncertain ? "text-amber-700 font-medium" : "text-sage-700"}>
                    {item.is_uncertain ? "Needs Check" : "Catalogue Match"}
                  </span>
                </div>
              ))}
            </div>

            {rx.status === "Awaiting Pharmacist Review" && (
              <div className="flex flex-wrap gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => reviewMutation.mutate({ id: rx.id, decision: "Approved" })}
                  className="btn-primary text-xs py-1.5 px-3"
                >
                  Approve (Pharmacist)
                </button>
                <button
                  type="button"
                  onClick={() =>
                    reviewMutation.mutate({ id: rx.id, decision: "Additional Information Required" })
                  }
                  className="btn-secondary text-xs py-1.5 px-3"
                >
                  Request Info
                </button>
                <button
                  type="button"
                  onClick={() => reviewMutation.mutate({ id: rx.id, decision: "Rejected" })}
                  className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-100"
                >
                  Reject
                </button>
              </div>
            )}
          </div>
        ))}
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Upload Prescription Document">
        <div className="space-y-3">
          <select
            className="input-field"
            value={customerId}
            onChange={(e) => setCustomerId(e.target.value)}
          >
            <option value="">Select customer...</option>
            {customers.map((c) => (
              <option key={c.id} value={c.id}>
                {c.full_name} ({c.phone})
              </option>
            ))}
          </select>
          <select
            className="input-field"
            value={orderId}
            onChange={(e) => setOrderId(e.target.value)}
          >
            <option value="">Link to order (optional)...</option>
            {orders.map((o) => (
              <option key={o.id} value={o.id}>
                {o.order_number} ({o.status})
              </option>
            ))}
          </select>
          <input
            className="input-field"
            placeholder="Optional handwritten medicine note for OCR"
            value={ocrHint}
            onChange={(e) => setOcrHint(e.target.value)}
          />
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp,application/pdf"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
            className="text-xs"
          />
          <button
            type="button"
            className="w-full btn-primary"
            disabled={!customerId || !file}
            onClick={() => uploadMutation.mutate()}
          >
            Upload & Run OCR
          </button>
        </div>
      </Modal>
    </div>
  );
}
