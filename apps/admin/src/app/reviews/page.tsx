"use client";

import React, { useEffect, useState } from "react";
import { adminFetch } from "@/lib/api";
import { badgeClass, fmtStatus } from "@/lib/format";
import { useAdmin } from "@/components/AdminProvider";

interface Rev { id: string; product_name: string; customer_name: string; rating: number; title: string; body: string; status: string; brand_reply: string; }

export default function AdminReviewsPage() {
  const { toast } = useAdmin();
  const [items, setItems] = useState<Rev[]>([]);
  const load = () => { adminFetch<{ items: Rev[] }>("/reviews/").then((r) => setItems(r.items)).catch(() => null); };
  useEffect(load, []);

  const act = async (id: string, status: string) => {
    await adminFetch(`/reviews/${id}/`, { method: "PATCH", body: JSON.stringify({ status }) });
    toast(`Review ${status}`);
    load();
  };

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold text-ink">Review Moderation</h1>
      <div className="space-y-3">
        {items.map((r) => (
          <div key={r.id} className="adm-card p-5 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <span className="font-semibold text-ink">{r.product_name}</span>
                <span className="ml-2 text-muted">by {r.customer_name} · {"★".repeat(r.rating)}</span>
              </div>
              <span className={`rounded border px-2 py-0.5 text-[10px] ${badgeClass(r.status)}`}>{fmtStatus(r.status)}</span>
            </div>
            {r.title && <p className="mt-2 font-medium text-ink">{r.title}</p>}
            <p className="mt-1 text-muted">{r.body}</p>
            <div className="mt-3 flex gap-2">
              {r.status !== "published" && <button onClick={() => act(r.id, "published")} className="adm-btn-primary px-2.5 py-1 text-[11px]">Approve</button>}
              {r.status !== "rejected" && <button onClick={() => act(r.id, "rejected")} className="adm-btn-secondary px-2.5 py-1 text-[11px]">Reject</button>}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
