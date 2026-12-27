"use client";

import React, { useEffect, useState } from "react";
import { adminFetch, AdminApiError } from "@/lib/api";
import { badgeClass, fmtStatus } from "@/lib/format";
import { useAdmin } from "@/components/AdminProvider";

interface CmsItem { id: string; type: string; slug: string; title: string; status: string; version: number; is_tbd: boolean; requires_owner_approval: boolean; }

export default function AdminCmsPage() {
  const { toast } = useAdmin();
  const [items, setItems] = useState<CmsItem[]>([]);
  const load = () => { adminFetch<{ items: CmsItem[] }>("/content/").then((r) => setItems(r.items)).catch(() => null); };
  useEffect(load, []);

  const setStatus = async (id: string, status: string) => {
    try {
      const res = await adminFetch<{ status: string }>(`/content/${id}/`, { method: "PATCH", body: JSON.stringify({ status }) });
      toast(res.status === "pending_approval" ? "Saved as Pending Owner Approval (BR-C01)" : `Status updated to ${fmtStatus(res.status)}`);
      load();
    } catch (err) {
      toast(err instanceof AdminApiError ? err.message : "Failed", "error");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-ink">Content Management (CMS)</h1>
        <p className="text-xs text-muted">Policy pages require Owner approval to publish (PRD BR-C01 / UAT-42).</p>
      </div>
      <div className="adm-card overflow-x-auto">
        <table className="w-full text-left">
          <thead className="border-b border-borderLight bg-canvas">
            <tr><th className="adm-th">Type</th><th className="adm-th">Title</th><th className="adm-th">Ver</th><th className="adm-th">TBD</th><th className="adm-th">Status</th><th className="adm-th">Action</th></tr>
          </thead>
          <tbody className="divide-y divide-borderLight text-xs">
            {items.map((i) => (
              <tr key={i.id}>
                <td className="adm-td uppercase text-muted">{i.type}</td>
                <td className="adm-td font-medium">{i.title}</td>
                <td className="adm-td">v{i.version}</td>
                <td className="adm-td">{i.is_tbd ? <span className="text-amber-800">Needs Approval</span> : "—"}</td>
                <td className="adm-td"><span className={`rounded border px-2 py-0.5 text-[11px] ${badgeClass(i.status)}`}>{fmtStatus(i.status)}</span></td>
                <td className="adm-td">
                  <div className="flex gap-1.5">
                    <button onClick={() => setStatus(i.id, "published")} className="adm-btn-primary px-2 py-1 text-[11px]">Publish</button>
                    <button onClick={() => setStatus(i.id, "draft")} className="adm-btn-secondary px-2 py-1 text-[11px]">Draft</button>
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
