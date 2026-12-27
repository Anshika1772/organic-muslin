const SYMBOLS: Record<string, string> = { INR: "₹", USD: "$", GBP: "£", EUR: "€" };

export function fmtMoney(minor: number, currency: string = "INR"): string {
  const sym = SYMBOLS[(currency || "INR").toUpperCase()] || `${currency} `;
  return `${sym}${((minor || 0) / 100).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export function fmtStatus(s: string): string {
  return (s || "").replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export function badgeClass(status: string): string {
  switch (status) {
    case "published":
    case "verified":
    case "delivered":
    case "completed":
    case "captured":
    case "active":
    case "approved":
      return "bg-emerald-50 text-emerald-800 border-emerald-200";
    case "pending":
    case "pending_payment":
    case "requested":
    case "processing":
    case "packed":
    case "draft":
      return "bg-amber-50 text-amber-800 border-amber-200";
    case "shipped":
    case "paid":
      return "bg-sky-50 text-sky-800 border-sky-200";
    case "cancelled":
    case "rejected":
    case "failed":
    case "payment_failed":
    case "archived":
      return "bg-rose-50 text-rose-800 border-rose-200";
    default:
      return "bg-gray-100 text-gray-700 border-gray-200";
  }
}
