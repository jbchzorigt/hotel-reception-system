// Money formatting. Amounts arrive as decimal strings (e.g. "120000.00").

export function formatMoney(amount: string | number, currency = "MNT"): string {
  const n = typeof amount === "string" ? Number(amount) : amount;
  if (!Number.isFinite(n)) return String(amount);
  try {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency,
      maximumFractionDigits: 2,
    }).format(n);
  } catch {
    // Unknown currency code — fall back to a plain grouped number + code.
    return `${new Intl.NumberFormat("en-US").format(n)} ${currency}`;
  }
}
