import { apiRequest } from "./api";
import type { Prescription } from "@/types";

export const prescriptionService = {
  listPrescriptions: (statusFilter?: string) =>
    apiRequest<Prescription[]>(
      statusFilter
        ? `/prescriptions?status_filter=${encodeURIComponent(statusFilter)}`
        : "/prescriptions"
    ),

  uploadPrescription: (formData: FormData) =>
    apiRequest<Prescription>("/prescriptions/upload", {
      method: "POST",
      body: formData,
    }),

  reviewPrescription: (
    prescriptionId: string,
    payload: {
      decision: "Approved" | "Rejected" | "Additional Information Required";
      notes?: string;
    }
  ) =>
    apiRequest<Prescription>(`/prescriptions/${prescriptionId}/review`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
