// Invoices and guest payments.

import { apiGet, apiPost } from "./api";

export type GuestPaymentMethod = "cash" | "card" | "qpay";
export type PaymentStatus = "pending" | "paid" | "failed" | "refunded";
export type InvoicePaymentStatus = "unpaid" | "partially_paid" | "paid" | "refunded";

export const PAYMENT_METHOD_LABELS: Record<GuestPaymentMethod, string> = {
  cash: "Cash",
  card: "Card",
  qpay: "QPay",
};

export const INVOICE_STATUS_STYLE: Record<InvoicePaymentStatus, string> = {
  unpaid: "bg-rose-100 text-rose-700",
  partially_paid: "bg-amber-100 text-amber-800",
  paid: "bg-emerald-100 text-emerald-700",
  refunded: "bg-slate-100 text-slate-600",
};

export const INVOICE_STATUS_LABELS: Record<InvoicePaymentStatus, string> = {
  unpaid: "Unpaid",
  partially_paid: "Partially paid",
  paid: "Paid",
  refunded: "Refunded",
};

export interface Payment {
  id: string;
  invoice_id: string;
  shift_id: string | null;
  method: GuestPaymentMethod;
  amount: string;
  status: PaymentStatus;
  provider_reference: string | null;
  received_by_user_id: string | null;
  paid_at: string | null;
  created_at: string;
}

export interface InvoiceDetail {
  id: string;
  tenant_id: string;
  hotel_id: string;
  guest_stay_id: string;
  guest_id: string;
  nights: number;
  room_charge: string;
  minibar_charge: string;
  other_charge: string;
  discount_amount: string;
  total_amount: string;
  currency: string;
  payment_status: InvoicePaymentStatus;
  payments: Payment[];
}

export interface CreatePaymentInput {
  method: GuestPaymentMethod;
  amount: string;
  shift_id?: string;
  provider_reference?: string;
}

export function getInvoice(invoiceId: string): Promise<InvoiceDetail> {
  return apiGet<InvoiceDetail>(`/api/v1/invoices/${invoiceId}`);
}

export function listHotelInvoices(
  hotelId: string,
): Promise<{ items: InvoiceDetail[]; total: number }> {
  return apiGet(`/api/v1/hotels/${hotelId}/invoices`);
}

export function createPayment(invoiceId: string, input: CreatePaymentInput): Promise<Payment> {
  return apiPost<Payment>(`/api/v1/invoices/${invoiceId}/payments`, input);
}

// Sum of PAID payments on an invoice.
export function paidTotal(inv: InvoiceDetail): number {
  return inv.payments
    .filter((p) => p.status === "paid")
    .reduce((acc, p) => acc + Number(p.amount), 0);
}

export function remainingDue(inv: InvoiceDetail): number {
  return Math.max(0, Number(inv.total_amount) - paidTotal(inv));
}
