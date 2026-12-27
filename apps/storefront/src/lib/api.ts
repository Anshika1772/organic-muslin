const API_BASE =
  typeof window === "undefined"
    ? process.env.BACKEND_INTERNAL_URL
      ? `${process.env.BACKEND_INTERNAL_URL}/api/v1`
      : "http://127.0.0.1:8000/api/v1"
    : "/api/v1";

export class ApiError extends Error {
  code: string;
  status: number;
  fields: Record<string, string>;
  details?: unknown;

  constructor(code: string, message: string, status: number, fields: Record<string, string> = {}, details?: unknown) {
    super(message);
    this.code = code;
    this.status = status;
    this.fields = fields;
    this.details = details;
  }
}

export function getStoredCartKey(): string {
  if (typeof window === "undefined") return "";
  return window.localStorage.getItem("omd_cart_key") || "";
}

export function setStoredCartKey(key?: string) {
  if (typeof window === "undefined" || !key) return;
  window.localStorage.setItem("omd_cart_key", key);
}

export function getStoredCustomerToken(): string {
  if (typeof window === "undefined") return "";
  return window.localStorage.getItem("omd_customer_token") || "";
}

export function setStoredCustomerToken(tok?: string | null) {
  if (typeof window === "undefined") return;
  if (tok) window.localStorage.setItem("omd_customer_token", tok);
  else window.localStorage.removeItem("omd_customer_token");
}

export async function apiFetch<T = unknown>(
  path: string,
  options: RequestInit & { country?: string } = {}
): Promise<T> {
  const { country, headers: customHeaders, ...rest } = options;
  const headers: Record<string, string> = {
    ...(rest.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
    ...(customHeaders as Record<string, string>),
  };

  if (typeof window !== "undefined") {
    const cartKey = getStoredCartKey();
    if (cartKey) headers["X-Cart-Key"] = cartKey;
    const custToken = getStoredCustomerToken();
    if (custToken) headers["X-Customer-Token"] = custToken;
    const savedCountry = country || window.localStorage.getItem("omd_country") || "IN";
    headers["X-Country"] = savedCountry;
  } else if (country) {
    headers["X-Country"] = country;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...rest,
    headers,
    credentials: "include",
    cache: options.cache || "no-store",
  });

  const text = await res.text();
  let json: Record<string, unknown> = {};
  try {
    json = text ? JSON.parse(text) : {};
  } catch {
    json = {};
  }

  if (!res.ok) {
    const err = (json.error as { code?: string; message?: string; fields?: Record<string, string>; details?: unknown }) || {};
    throw new ApiError(
      err.code || "INTERNAL_ERROR",
      err.message || "Something went wrong. Please try again.",
      res.status,
      err.fields || {},
      err.details
    );
  }

  if (typeof (json as { cart_key?: string }).cart_key === "string") {
    setStoredCartKey((json as { cart_key?: string }).cart_key);
  }

  return json as T;
}
