const SYMBOLS: Record<string, string> = {
  INR: "₹",
  USD: "$",
  GBP: "£",
  EUR: "€",
  AED: "AED ",
};

export function formatMoney(amountMinor: number, currency: string = "INR"): string {
  const cur = (currency || "INR").toUpperCase();
  const symbol = SYMBOLS[cur] || `${cur} `;
  const major = (amountMinor || 0) / 100;
  return `${symbol}${major.toLocaleString("en-IN", {
    minimumFractionDigits: Number.isInteger(major) ? 0 : 2,
    maximumFractionDigits: 2,
  })}`;
}

export function formatStatusLabel(status: string): string {
  return (status || "")
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}
