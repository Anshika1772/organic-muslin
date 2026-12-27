"use client";

import React, { useEffect, useState } from "react";
import { adminFetch, AdminApiError } from "@/lib/api";
import { badgeClass, fmtMoney, fmtStatus } from "@/lib/format";
import { useAdmin } from "@/components/AdminProvider";

interface RetItem {
  id: string;
  number: string;
  order_number: string;
  customer_email: string;
  status: string;
  reason: string;
  comment: string;
  suggested_refund_minor: number;
  currency: string;
  allowed_transitions: string[];
  created_at: string;
}

export default function AdminReturnsPage() {
  const { toast } = useAdmin();
  const [items, setItems] = useState<RetItem[]>([]);

  const load = () => {
    adminFetch<{ items: RetItem[] }>("/returns/").then((r) => setItems(r.items));
  };
  useEffect(load, []);

  const act = async (id: string, status: string, extra: Record<string, unknown> = {}) => {
    try {
      await adminFetch(`/returns/${id}/`, { method: "PATCH", body: JSON.stringify({ status, ...extra }) });
      toast(`Return moved to ${fmtStatus(status)}`);
      load();
    } catch (err) {
      toast(err instanceof AdminApiError ? err.message : "Action failed", "error");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-ink">Returns Queue</h1>
        <p className="text-xs text-muted">Inspection routes items back to available stock or marks damaged (BR-S05).</p>
      </div>
      <div className="adm-card overflow-x-auto">
        <table className="w-full text-left">
          <thead className="border-b border-borderLight bg-canvas">
            <tr><th className="adm-th">Return #</th><th className="adm-th">Order</th><th className="adm-th">Reason</th><th className="adm-th">Est. Refund</th><th className="adm-th">Status</th><th className="adm-th">Actions</th></tr>
          </thead>
          <tbody className="divide-y divide-borderLight text-xs">
            {items.map((r) => (
              <tr key={r.id}>
                <td className="adm-td font-mono font-medium text-primary">{r.number}</td>
                <td className="adm-td font-mono">{r.order_number}</td>
                <td className="adm-td">
                  <p className="font-medium">{fmtStatus(r.reason)}</p>
                  <p className="text-muted">{r.comment}</p>
                </td>
                <td className="adm-td">{fmtMoney(r.suggested_refund_minor, r.currency)}</td>
                <td className="adm-td"><span className={`rounded border px-2 py-0.5 text-[11px] ${badgeClass(r.status)}`}>{fmtStatus(r.status)}</span></td>
                <td className="adm-td">
                  <div className="flex flex-wrap gap-1.5">
                    {r.allowed_transitions.map((st) => (
                      <button
                        key={st}
                        onClick={() =>
                          act(
                            r.id,
                            st,
                            st === "rejected"
                              ? { decision_note: "Outside policy condition" }
                              : st === "inspected"
                              ? { condition: "restock", inspection_note: "Passed inspection" }
                              : {}
                          )
                        }
                        className={st === "rejected" ? "adm-btn-secondary px-2 py-1 text-[11px]" : "adm-btn-primary px-2 py-1 text-[11px]"}
                      >
                        {fmtStatus(st)}
                      </button>
                    ))}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
