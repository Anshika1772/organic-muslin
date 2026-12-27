"use client";

import React, { useEffect, useState } from "react";
import { adminFetch } from "@/lib/api";
import { badgeClass, fmtStatus } from "@/lib/format";

interface Notif { id: string; channel: string; template: string; recipient: string; subject: string; status: string; created_at: string; }

export default function AdminNotificationsPage() {
  const [items, setItems] = useState<Notif[]>([]);
  useEffect(() => { adminFetch<{ items: Notif[] }>("/notifications/").then((r) => setItems(r.items)).catch(() => null); }, []);

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold text-ink">Notifications Log</h1>
      <div className="adm-card overflow-x-auto">
        <table className="w-full text-left">
          <thead className="border-b border-borderLight bg-canvas">
            <tr><th className="adm-th">Channel</th><th className="adm-th">Template</th><th className="adm-th">Recipient</th><th className="adm-th">Subject</th><th className="adm-th">Status</th><th className="adm-th">Time</th></tr>
          </thead>
          <tbody className="divide-y divide-borderLight text-xs">
            {items.length === 0 ? (
              <tr><td colSpan={6} className="adm-td text-center text-muted">No notifications sent yet in this session.</td></tr>
            ) : (
              items.map((n) => (
                <tr key={n.id}>
                  <td className="adm-td uppercase">{n.channel}</td>
                  <td className="adm-td font-mono">{n.template}</td>
                  <td className="adm-td">{n.recipient}</td>
                  <td className="adm-td">{n.subject}</td>
                  <td className="adm-td"><span className={`rounded border px-2 py-0.5 text-[11px] ${badgeClass(n.status)}`}>{fmtStatus(n.status)}</span></td>
                  <td className="adm-td text-muted">{new Date(n.created_at).toLocaleString()}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
