// Tenant subscriptions (PLATFORM_ADMIN). Provider secrets are never exposed.

import { apiGet, apiPost } from "./api";

export type SubscriptionStatus =
  | "pending_payment"
  | "active"
  | "past_due"
  | "suspended"
  | "expired"
  | "cancelled";

export type PlanMonths = 3 | 6 | 9 | 12;
export const PLAN_MONTHS: PlanMonths[] = [3, 6, 9, 12];

export const SUBSCRIPTION_STATUS_STYLE: Record<SubscriptionStatus, string> = {
  pending_payment: "bg-amber-100 text-amber-800",
  active: "bg-emerald-100 text-emerald-700",
  past_due: "bg-orange-100 text-orange-700",
  suspended: "bg-rose-100 text-rose-700",
  expired: "bg-slate-100 text-slate-600",
  cancelled: "bg-slate-100 text-slate-600",
};

export interface Plan {
  id: string;
  code: string;
  name: string;
  duration_months: number;
  price_amount: string;
  currency: string;
}

export interface SubscriptionStatusResponse {
  tenant_id: string;
  has_subscription: boolean;
  status: SubscriptionStatus | null;
  is_active: boolean;
  starts_at: string | null;
  ends_at: string | null;
  plan: Plan | null;
}

export interface QPayInvoice {
  provider: string;
  provider_invoice_id: string;
  qr_text: string | null;
  deeplink: string | null;
  status: string;
}

export interface SubscriptionInvoice {
  id: string;
  subscription_id: string;
  amount: string;
  currency: string;
  status: string;
  paid_at: string | null;
  qpay_invoice: QPayInvoice | null;
}

export interface Subscription {
  id: string;
  tenant_id: string;
  status: SubscriptionStatus;
  starts_at: string | null;
  ends_at: string | null;
  plan: Plan;
}

export interface CreateSubscriptionResponse {
  subscription: Subscription;
  invoice: SubscriptionInvoice;
}

export function getSubscriptionStatus(tenantId: string): Promise<SubscriptionStatusResponse> {
  return apiGet<SubscriptionStatusResponse>(
    `/api/v1/platform/tenants/${tenantId}/subscription-status`,
  );
}

export function createSubscription(
  tenantId: string,
  planMonths: PlanMonths,
): Promise<CreateSubscriptionResponse> {
  return apiPost<CreateSubscriptionResponse>(
    `/api/v1/platform/tenants/${tenantId}/subscriptions`,
    { plan_months: planMonths },
  );
}

export function mockPay(invoiceId: string): Promise<Subscription> {
  return apiPost<Subscription>(`/api/v1/platform/subscription-invoices/${invoiceId}/mock-pay`);
}
