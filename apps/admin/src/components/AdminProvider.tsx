"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { adminFetch, setAdminToken } from "@/lib/api";
import { CheckCircle2, AlertCircle, X } from "lucide-react";

export interface AdminUserInfo {
  id: string;
  email: string;
  full_name: string;
  role: "owner" | "operations" | "support" | "finance";
  permissions: Record<string, string>;
  mfa_enabled: boolean;
}

interface Toast {
  id: number;
  type: "success" | "error";
  message: string;
}

interface AdminContextValue {
  admin: AdminUserInfo | null;
  loading: boolean;
  setAdmin: (a: AdminUserInfo | null) => void;
  logout: () => Promise<void>;
  hasPerm: (module: string) => boolean;
  toast: (message: string, type?: "success" | "error") => void;
}

const AdminContext = createContext<AdminContextValue | null>(null);

export function AdminProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [admin, setAdmin] = useState<AdminUserInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [toasts, setToasts] = useState<Toast[]>([]);

  const toast = useCallback((message: string, type: "success" | "error" = "success") => {
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setToasts((p) => [...p, { id, type, message }]);
    setTimeout(() => setToasts((p) => p.filter((t) => t.id !== id)), 4000);
  }, []);

  useEffect(() => {
    adminFetch<{ admin: AdminUserInfo }>("/me/")
      .then((res) => setAdmin(res.admin))
      .catch(() => {
        setAdmin(null);
        if (pathname !== "/login") router.replace("/login");
      })
      .finally(() => setLoading(false));
  }, [pathname, router]);

  const logout = useCallback(async () => {
    try {
      await adminFetch("/auth/logout/", { method: "POST" });
    } catch {
      // ignore
    }
    setAdminToken(null);
    setAdmin(null);
    router.replace("/login");
  }, [router]);

  const hasPerm = useCallback(
    (module: string) => {
      if (!admin) return false;
      const lvl = admin.permissions?.[module];
      return Boolean(lvl && lvl !== "-");
    },
    [admin]
  );

  return (
    <AdminContext.Provider value={{ admin, loading, setAdmin, logout, hasPerm, toast }}>
      {children}
      <div className="pointer-events-none fixed bottom-5 right-5 z-[100] flex flex-col gap-2">
        {toasts.map((t) => (
          <div
            key={t.id}
            className="pointer-events-auto flex items-center gap-2.5 rounded-md border border-borderLight bg-white px-4 py-3 text-xs font-medium text-ink shadow-lg"
          >
            {t.type === "error" ? (
              <AlertCircle className="h-4 w-4 text-rose-700" />
            ) : (
              <CheckCircle2 className="h-4 w-4 text-emerald-700" />
            )}
            <span>{t.message}</span>
            <button onClick={() => setToasts((p) => p.filter((x) => x.id !== t.id))}>
              <X className="h-3.5 w-3.5 text-muted" />
            </button>
          </div>
        ))}
      </div>
    </AdminContext.Provider>
  );
}

export function useAdmin() {
  const ctx = useContext(AdminContext);
  if (!ctx) throw new Error("useAdmin must be used inside AdminProvider");
  return ctx;
}
