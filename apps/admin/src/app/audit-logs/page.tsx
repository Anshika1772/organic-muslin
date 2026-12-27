"use client";

import React, { useEffect, useState } from "react";
import { adminFetch, AdminApiError } from "@/lib/api";

interface LogRow { id: string; actor_type: string; actor_label: string; action: string; entity: string; after: unknown; ip: string; created_at: string; }

export default function AdminAuditLogsPage() {
  const [items, setItems] = useState<LogRow[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    adminFetch<{ items: LogRow[] }>("/audit-logs/")
      .then((r) => setItems(r.items))
      .catch((e) => setError(e instanceof AdminApiError ? e.message : "Access denied."));
  }, []);

  if (error) return <div className="adm-card p-8 text-center text-sm text-rose-700">{error}</div>;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-ink">Immutable Audit Logs</h1>
        <p className="text-xs text-muted">Append-only trail of price, stock, refund, RBAC, PII reveal, and settings changes (FR-ADM-10).</p>
      </div>
      <div className="adm-card overflow-x-auto">
        <table className="w-full text-left">
          <thead className="border-b border-borderLight bg-canvas">
            <tr><th className="adm-th">Time</th><th className="adm-th">Actor</th><th className="adm-th">Action</th><th className="adm-th">Entity</th><th className="adm-th">Details</th></tr>
          </thead>
          <tbody className="divide-y divide-borderLight text-xs">
            {items.map((l) => (
              <tr key={l.id}>
                <td className="adm-td text-muted whitespace-nowrap">{new Date(l.created_at).toLocaleString()}</td>
                <td className="adm-td">{l.actor_label || l.actor_type}</td>
                <td className="adm-td font-mono font-medium text-primary">{l.action}</td>
                <td className="adm-td font-mono text-muted">{l.entity}</td>
                <td className="adm-td max-w-md truncate font-mono text-[11px] text-muted">{JSON.stringify(l.after || {})}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
