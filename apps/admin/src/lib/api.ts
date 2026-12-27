export class AdminApiError extends Error {
  code: string;
  status: number;
  fields: Record<string, unknown>;

  constructor(code: string, message: string, status: number, fields: Record<string, unknown> = {}) {
    super(message);
    this.code = code;
    this.status = status;
    this.fields = fields;
  }
}

export function getAdminToken(): string {
  if (typeof window === "undefined") return "";
  return window.localStorage.getItem("omd_admin_token") || "";
}

export function setAdminToken(tok: string | null) {
  if (typeof window === "undefined") return;
  if (tok) window.localStorage.setItem("omd_admin_token", tok);
  else window.localStorage.removeItem("omd_admin_token");
}

export async function adminFetch<T = unknown>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    ...(options.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
    ...(options.headers as Record<string, string>),
  };
  const tok = getAdminToken();
  if (tok) headers["X-Admin-Token"] = tok;

  const res = await fetch(`/api/v1/admin${path}`, {
    ...options,
    headers,
    credentials: "include",
    cache: "no-store",
  });

  const text = await res.text();
  let json: Record<string, unknown> = {};
  try {
    json = text ? JSON.parse(text) : {};
  } catch {
    json = {};
  }
  if (!res.ok) {
    const err = (json.error as { code?: string; message?: string; fields?: Record<string, unknown> }) || {};
    throw new AdminApiError(
      err.code || "INTERNAL_ERROR",
      err.message || "Request failed.",
      res.status,
      err.fields || {}
    );
  }
  return json as T;
}
