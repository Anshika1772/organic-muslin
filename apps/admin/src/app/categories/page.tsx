"use client";

import React, { useEffect, useState } from "react";
import { adminFetch, AdminApiError } from "@/lib/api";
import { useAdmin } from "@/components/AdminProvider";
import { badgeClass, fmtStatus } from "@/lib/format";

interface Cat { id: string; name: string; slug: string; sort_order: number; status: string; product_count: number; }
interface Col { id: string; name: string; slug: string; type: string; status: string; product_count: number; }

export default function AdminCategoriesPage() {
  const { toast } = useAdmin();
  const [cats, setCats] = useState<Cat[]>([]);
  const [cols, setCols] = useState<Col[]>([]);
  const [name, setName] = useState("");

  const load = () => {
    adminFetch<{ items: Cat[] }>("/categories/").then((r) => setCats(r.items));
    adminFetch<{ items: Col[] }>("/collections/").then((r) => setCols(r.items));
  };
  useEffect(load, []);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await adminFetch("/categories/", { method: "POST", body: JSON.stringify({ name }) });
      setName("");
      toast("Category created");
      load();
    } catch (err) {
      toast(err instanceof AdminApiError ? err.message : "Failed", "error");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-ink">Categories & Collections</h1>
        <p className="text-xs text-muted">Slug updates automatically create redirects (PRD 34.4).</p>
      </div>
      <form onSubmit={handleAdd} className="adm-card flex gap-3 p-4">
        <input required value={name} onChange={(e) => setName(e.target.value)} placeholder="New category name..." className="adm-input max-w-xs" />
        <button type="submit" className="adm-btn-primary">Add Category</button>
      </form>
      <div className="adm-card overflow-x-auto">
        <table className="w-full text-left">
          <thead className="border-b border-borderLight bg-canvas">
            <tr><th className="adm-th">Category</th><th className="adm-th">Slug</th><th className="adm-th">Products</th><th className="adm-th">Status</th></tr>
          </thead>
          <tbody className="divide-y divide-borderLight">
            {cats.map((c) => (
              <tr key={c.id}>
                <td className="adm-td font-medium">{c.name}</td>
                <td className="adm-td font-mono text-xs text-muted">{c.slug}</td>
                <td className="adm-td text-xs">{c.product_count}</td>
                <td className="adm-td"><span className={`rounded border px-2 py-0.5 text-[11px] ${badgeClass(c.status)}`}>{fmtStatus(c.status)}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="adm-card overflow-x-auto">
        <div className="border-b border-borderLight px-4 py-3 text-xs font-semibold uppercase tracking-wider text-muted">Collections</div>
        <table className="w-full text-left">
          <tbody className="divide-y divide-borderLight">
            {cols.map((c) => (
              <tr key={c.id}>
                <td className="adm-td font-medium">{c.name}</td>
                <td className="adm-td font-mono text-xs text-muted">{c.slug}</td>
                <td className="adm-td text-xs capitalize">{c.type}</td>
                <td className="adm-td text-xs">{c.product_count} products</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
