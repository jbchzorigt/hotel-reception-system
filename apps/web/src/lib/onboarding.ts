// Public self-signup + password reset (no auth token required).

import { apiPost } from "./api";

export type PlanMonths = 3 | 6 | 9 | 12;
export const PLAN_MONTHS: PlanMonths[] = [3, 6, 9, 12];

export interface SignupInput {
  owner_type: "organization" | "individual";
  organization_name?: string;
  individual_full_name?: string;
  registration_number?: string;
  phone: string;
  email: string;
  plan_months: PlanMonths;
}

export interface SignupResponse {
  invoice_id: string;
  amount: string;
  currency: string;
  plan_name: string;
  qr_text: string | null;
  deeplink: string | null;
}

export interface ConfirmSignupResponse {
  detail: string;
  login_email: string;
  dev_credentials: { email: string; password: string } | null;
}

export function signup(input: SignupInput): Promise<SignupResponse> {
  return apiPost<SignupResponse>("/api/v1/public/signup", input);
}

export function confirmSignupPayment(invoiceId: string): Promise<ConfirmSignupResponse> {
  return apiPost<ConfirmSignupResponse>(`/api/v1/public/signup/${invoiceId}/confirm-payment`);
}

export function requestPasswordReset(email: string): Promise<{ detail: string }> {
  return apiPost("/api/v1/auth/password-reset/request", { email });
}

export function confirmPasswordReset(
  email: string,
  code: string,
  newPassword: string,
): Promise<{ detail: string }> {
  return apiPost("/api/v1/auth/password-reset/confirm", {
    email,
    code,
    new_password: newPassword,
  });
}
