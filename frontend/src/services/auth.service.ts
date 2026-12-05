import { apiRequest } from "./api";
import type { Pharmacy, TokenResponse, User } from "@/types";

export const authService = {
  login: (email: string, password: string) =>
    apiRequest<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  register: (payload: {
    email: string;
    password: string;
    full_name: string;
    phone?: string;
    role: string;
    pharmacy_name?: string;
    drug_license_number?: string;
    city?: string;
    state?: string;
  }) =>
    apiRequest<TokenResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  me: () => apiRequest<User>("/auth/me"),

  getCurrentPharmacy: () => apiRequest<Pharmacy>("/pharmacies/current"),

  updateCurrentPharmacy: (payload: Partial<Pharmacy>) =>
    apiRequest<Pharmacy>("/pharmacies/current", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  listStaff: () =>
    apiRequest<
      Array<{
        id: string;
        user_id: string;
        staff_role: string;
        pharmacist_registration_number?: string;
        is_licensed_pharmacist: boolean;
        is_active: boolean;
        user_email?: string;
        user_name?: string;
      }>
    >("/pharmacies/staff"),

  addStaff: (payload: {
    email: string;
    full_name: string;
    phone?: string;
    password: string;
    staff_role: string;
    pharmacist_registration_number?: string;
    is_licensed_pharmacist: boolean;
  }) =>
    apiRequest("/pharmacies/staff", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
