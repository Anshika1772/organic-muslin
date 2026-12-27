"use client";

import React, { useEffect, useState } from "react";
import { Eye } from "lucide-react";
import { adminFetch, AdminApiError } from "@/lib/api";
import { useAdmin } from "@/components/AdminProvider";

interface Cust {
  id: string;
  full_name: string;
  email: string;
  phone: string;
  verified: boolean;
  orders_count: number;
  marketing_consent: boolean;
  whatsapp_consent: boolean;
  masked: boolean;
}

export default function AdminCustomersPage() {
  const { toast } = useAdmin();
  const [items, setItems] = useState<Cust[]>([]);
  const [revealed, setRevealed] = useState<Record<string, { email: string; phone: string }>>({});

  useEffect(() => {
    adminFetch<{ items: Cust[] }>("/customers/").then((r) => setItems(r.items)).catch(() => null);
  }, []);

  const revealPII = async (id: string) => {
    try {
      const res = await adminFetch<{ email: string; phone: string }>(`/customers/${id}/reveal/`, { method: "POST" });
      setRevealed((p) => ({ ...p, [id]: res }));
      toast("PII revealed and logged to Audit Trail");
    } catch (err) {
      toast(err instanceof AdminApiError ? err.message : "Failed to reveal PII", "error");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-ink">Customers</h1>
        <p className="text-xs text-muted">PII is masked by default for non-Owner roles. Revealing writes an immutable audit log entry (UAT-40).</p>
      </div>
      <div className="adm-card overflow-x-auto">
        <table className="w-full text-left">
          <thead className="border-b border-borderLight bg-canvas">
            <tr><th className="adm-th">Name</th><th className="adm-th">Email</th><th className="adm-th">Phone</th><th className="adm-th">Orders</th><th className="adm-th">Consents</th><th className="adm-th">Action</th></tr>
          </thead>
          <tbody className="divide-y divide-borderLight text-xs">
            {items.map((c) => (
              <tr key={c.id}>
                <td className="adm-td font-medium">{c.full_name}</td>
                <td className="adm-td font-mono">{revealed[c.id]?.email || c.email}</td>
                <td className="adm-td font-mono">{revealed[c.id]?.phone || c.phone || "—"}</td>
                <td className="adm-td">{c.orders_count}</td>
                <td className="adm-td text-muted">
                  {c.marketing_consent ? "Email " : ""}{c.whatsapp_consent ? "WhatsApp" : ""}{!c.marketing_consent && !c.whatsapp_consent ? "None" : ""}
                </td>
                <td className="adm-td">
                  {c.masked && !revealed[c.id] ? (
                    <button onClick={() => revealPII(c.id)} className="adm-btn-secondary px-2.5 py-1 text-[11px]">
                      <Eye className="h-3.5 w-3.5" /> Reveal (Audited)
                    </button>
                  ) : (
                    <span className="text-muted">{revealed[c.id] ? "Revealed" : "Full Access"}</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
