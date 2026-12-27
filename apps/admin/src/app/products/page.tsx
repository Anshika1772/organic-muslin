"use client";

import React, { useEffect, useState } from "react";
import { Plus, ShieldCheck, AlertCircle, X, Copy, Archive } from "lucide-react";
import { adminFetch, AdminApiError } from "@/lib/api";
import { badgeClass, fmtMoney, fmtStatus } from "@/lib/format";
import { useAdmin } from "@/components/AdminProvider";

interface AdminProduct {
  id: string;
  name: string;
  slug: string;
  category_id: string;
  category_name: string;
  description: string;
  material: string;
  care_text: string;
  seo_title: string;
  seo_description: string;
  status: string;
  image: string;
  variants_count: number;
  available_stock: number;
  price_min_minor: number;
  variants: { id: string; sku: string; size: string; colour: string; price_minor: number; weight_g: number; available_stock: number }[];
  images: { id: string; url: string; alt_text: string }[];
  certifications: { id: string; number: string; status: string; expires_at: string; valid_for_display: boolean }[];
  publish_checks_failing: string[];
  has_orders: boolean;
}

export default function AdminProductsPage() {
  const { toast } = useAdmin();
  const [products, setProducts] = useState<AdminProduct[]>([]);
  const [categories, setCategories] = useState<{ id: string; name: string }[]>([]);
  const [certs, setCerts] = useState<{ id: string; number: string; status: string; expires_at: string; valid_for_display: boolean }[]>([]);
  const [editing, setEditing] = useState<AdminProduct | null>(null);
  const [creating, setCreating] = useState(false);
  const [tab, setTab] = useState("general");
  const [newForm, setNewForm] = useState({ name: "", category_id: "", description: "", care_text: "", material: "", sku: "OMD-SWD-NEW-IVR-ONE", price_minor: "79900", weight_g: "200" });
  const [editForm, setEditForm] = useState<Partial<AdminProduct> & { certification_id?: string }>({});
  const [newImgUrl, setNewImgUrl] = useState("");
  const [newImgAlt, setNewImgAlt] = useState("");
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    Promise.all([
      adminFetch<{ items: AdminProduct[] }>("/products/"),
      adminFetch<{ items: { id: string; name: string }[] }>("/categories/"),
      adminFetch<{ items: { id: string; number: string; status: string; expires_at: string; valid_for_display: boolean }[] }>("/certifications/"),
    ])
      .then(([p, c, ct]) => {
        setProducts(p.items);
        setCategories(c.items);
        setCerts(ct.items);
        if (c.items[0]) setNewForm((f) => ({ ...f, category_id: f.category_id || c.items[0].id }));
      })
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await adminFetch("/products/", {
        method: "POST",
        body: JSON.stringify({
          name: newForm.name,
          category_id: newForm.category_id,
          description: newForm.description,
          care_text: newForm.care_text,
          material: newForm.material,
          variants: [{ sku: newForm.sku, size: "ONE", colour: "Ivory", price_minor: Number(newForm.price_minor), weight_g: Number(newForm.weight_g), initial_stock: 10 }],
        }),
      });
      toast("Product draft created");
      setCreating(false);
      load();
    } catch (err) {
      toast(err instanceof AdminApiError ? err.message : "Failed to create product", "error");
    }
  };

  const handlePublish = async (p: AdminProduct) => {
    try {
      await adminFetch(`/products/${p.id}/`, { method: "PATCH", body: JSON.stringify({ status: "published" }) });
      toast(`Published ${p.name}`);
      load();
    } catch (err) {
      if (err instanceof AdminApiError) {
        const checks = (err.fields?.checks as string[]) || [];
        toast(checks[0] || err.message, "error");
      }
    }
  };

  const handleSaveEdit = async () => {
    if (!editing) return;
    try {
      await adminFetch(`/products/${editing.id}/`, {
        method: "PATCH",
        body: JSON.stringify({
          name: editForm.name,
          description: editForm.description,
          material: editForm.material,
          care_text: editForm.care_text,
          seo_title: editForm.seo_title,
          seo_description: editForm.seo_description,
          images: (editForm.images || []).map((im) => ({ url: im.url, alt_text: im.alt_text })),
          certification_id: editForm.certification_id || undefined,
        }),
      });
      toast("Product updated");
      setEditing(null);
      load();
    } catch (err) {
      toast(err instanceof AdminApiError ? err.message : "Save failed", "error");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-ink">Products</h1>
          <p className="text-xs text-muted">Mandatory publish checks prevent incomplete products from going live.</p>
        </div>
        <button onClick={() => setCreating(true)} className="adm-btn-primary">
          <Plus className="h-3.5 w-3.5" /> New Product Draft
        </button>
      </div>

      <div className="adm-card overflow-x-auto">
        <table className="w-full text-left">
          <thead className="border-b border-borderLight bg-canvas">
            <tr>
              <th className="adm-th">Product</th>
              <th className="adm-th">Category</th>
              <th className="adm-th">Status</th>
              <th className="adm-th">Variants</th>
              <th className="adm-th">Stock</th>
              <th className="adm-th">From</th>
              <th className="adm-th">Cert</th>
              <th className="adm-th">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-borderLight">
            {loading ? (
              <tr><td colSpan={8} className="adm-td text-center text-muted">Loading...</td></tr>
            ) : (
              products.map((p) => (
                <tr key={p.id} className="hover:bg-canvas/50">
                  <td className="adm-td">
                    <div className="flex items-center gap-3">
                      {p.image ? <img src={p.image} alt={p.name} className="h-10 w-8 rounded object-cover" /> : <div className="h-10 w-8 rounded bg-borderLight" />}
                      <div>
                        <p className="font-medium text-ink">{p.name}</p>
                        <p className="font-mono text-[11px] text-muted">{p.slug}</p>
                      </div>
                    </div>
                  </td>
                  <td className="adm-td text-xs text-muted">{p.category_name}</td>
                  <td className="adm-td">
                    <span className={`inline-block rounded border px-2 py-0.5 text-[11px] font-medium ${badgeClass(p.status)}`}>
                      {fmtStatus(p.status)}
                    </span>
                  </td>
                  <td className="adm-td text-xs">{p.variants_count}</td>
                  <td className="adm-td text-xs font-medium">{p.available_stock}</td>
                  <td className="adm-td text-xs">{fmtMoney(p.price_min_minor)}</td>
                  <td className="adm-td">
                    {p.certifications.some((c) => c.valid_for_display) ? (
                      <ShieldCheck className="h-4 w-4 text-emerald-700" />
                    ) : (
                      <span className="text-[11px] text-muted">—</span>
                    )}
                  </td>
                  <td className="adm-td">
                    <div className="flex items-center gap-1.5">
                      <button
                        onClick={() => { setEditing(p); setEditForm({ ...p }); setTab("general"); }}
                        className="adm-btn-secondary px-2.5 py-1 text-[11px]"
                      >
                        Edit
                      </button>
                      {p.status !== "published" && (
                        <button onClick={() => handlePublish(p)} className="adm-btn-primary px-2.5 py-1 text-[11px]">
                          Publish
                        </button>
                      )}
                      <button
                        onClick={async () => {
                          await adminFetch(`/products/${p.id}/`, { method: "PATCH", body: JSON.stringify({ action: "duplicate" }) });
                          toast("Duplicated as draft");
                          load();
                        }}
                        title="Duplicate"
                        className="rounded p-1 text-muted hover:bg-canvas hover:text-ink"
                      >
                        <Copy className="h-3.5 w-3.5" />
                      </button>
                      <button
                        onClick={async () => {
                          await adminFetch(`/products/${p.id}/`, { method: "DELETE" });
                          toast("Archived / removed");
                          load();
                        }}
                        title={p.has_orders ? "Archive (has orders)" : "Delete"}
                        className="rounded p-1 text-muted hover:bg-canvas hover:text-rose-700"
                      >
                        <Archive className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Create Draft Modal */}
      {creating && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <form onSubmit={handleCreate} className="w-full max-w-lg space-y-4 rounded-lg bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between border-b border-borderLight pb-3">
              <h2 className="text-base font-semibold">Create Product Draft</h2>
              <button type="button" onClick={() => setCreating(false)}><X className="h-4 w-4" /></button>
            </div>
            <div>
              <label className="adm-label">Product Name *</label>
              <input required value={newForm.name} onChange={(e) => setNewForm({ ...newForm, name: e.target.value })} className="adm-input" />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="adm-label">Category *</label>
                <select value={newForm.category_id} onChange={(e) => setNewForm({ ...newForm, category_id: e.target.value })} className="adm-input">
                  {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
              </div>
              <div>
                <label className="adm-label">Initial SKU *</label>
                <input required value={newForm.sku} onChange={(e) => setNewForm({ ...newForm, sku: e.target.value.toUpperCase() })} className="adm-input font-mono text-xs" />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="adm-label">Price (minor units / paise) *</label>
                <input type="number" required value={newForm.price_minor} onChange={(e) => setNewForm({ ...newForm, price_minor: e.target.value })} className="adm-input" />
              </div>
              <div>
                <label className="adm-label">Weight (g) *</label>
                <input type="number" required value={newForm.weight_g} onChange={(e) => setNewForm({ ...newForm, weight_g: e.target.value })} className="adm-input" />
              </div>
            </div>
            <div>
              <label className="adm-label">Description (min 50 chars to publish)</label>
              <textarea rows={2} value={newForm.description} onChange={(e) => setNewForm({ ...newForm, description: e.target.value })} className="adm-input" />
            </div>
            <div>
              <label className="adm-label">Care Instructions</label>
              <input value={newForm.care_text} onChange={(e) => setNewForm({ ...newForm, care_text: e.target.value })} className="adm-input" />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setCreating(false)} className="adm-btn-secondary">Cancel</button>
              <button type="submit" className="adm-btn-primary">Create Draft</button>
            </div>
          </form>
        </div>
      )}

      {/* 8-Tab Edit Modal (PRD 34.3) */}
      {editing && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <div className="flex max-h-[88vh] w-full max-w-3xl flex-col rounded-lg bg-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-borderLight px-6 py-4">
              <div>
                <h2 className="text-base font-semibold">{editing.name}</h2>
                <p className="text-xs text-muted">Status: {fmtStatus(editing.status)}</p>
              </div>
              <button onClick={() => setEditing(null)}><X className="h-4 w-4" /></button>
            </div>
            <div className="flex gap-1 overflow-x-auto border-b border-borderLight bg-canvas px-4 py-2 text-xs">
              {["general", "variants", "images", "specs", "care", "certification", "seo", "history"].map((t) => (
                <button
                  key={t}
                  onClick={() => setTab(t)}
                  className={`rounded px-3 py-1.5 font-medium capitalize ${tab === t ? "bg-white text-primary shadow-sm" : "text-muted hover:text-ink"}`}
                >
                  {t}
                </button>
              ))}
            </div>
            <div className="flex-1 overflow-y-auto p-6 text-sm">
              {editing.publish_checks_failing.length > 0 && (
                <div className="mb-4 rounded-md border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                  <p className="flex items-center gap-1.5 font-semibold"><AlertCircle className="h-4 w-4" /> Publish checklist items pending:</p>
                  <ul className="mt-1 list-disc pl-5">
                    {editing.publish_checks_failing.map((f) => <li key={f}>{f}</li>)}
                  </ul>
                </div>
              )}
              {tab === "general" && (
                <div className="space-y-4">
                  <div>
                    <label className="adm-label">Product Name</label>
                    <input value={editForm.name || ""} onChange={(e) => setEditForm({ ...editForm, name: e.target.value })} className="adm-input" />
                  </div>
                  <div>
                    <label className="adm-label">Description (HTML sanitized on server)</label>
                    <textarea rows={4} value={editForm.description || ""} onChange={(e) => setEditForm({ ...editForm, description: e.target.value })} className="adm-input" />
                  </div>
                </div>
              )}
              {tab === "variants" && (
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-borderLight text-muted">
                    <tr><th className="py-2">SKU</th><th>Colour</th><th>Size</th><th>Price</th><th>Stock</th></tr>
                  </thead>
                  <tbody className="divide-y divide-borderLight">
                    {editing.variants.map((v) => (
                      <tr key={v.id}>
                        <td className="py-2 font-mono">{v.sku}</td>
                        <td>{v.colour}</td><td>{v.size}</td><td>{fmtMoney(v.price_minor)}</td><td>{v.available_stock}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
              {tab === "images" && (
                <div className="space-y-4">
                  <div className="grid grid-cols-3 gap-3">
                    {(editForm.images || []).map((img, idx) => (
                      <div key={img.id || idx} className="rounded border border-borderLight p-2">
                        <img src={img.url} alt={img.alt_text} className="aspect-[3/4] w-full rounded object-cover" />
                        <p className="mt-1 truncate text-[10px] text-muted">{img.alt_text}</p>
                        <button
                          type="button"
                          onClick={() =>
                            setEditForm({
                              ...editForm,
                              images: (editForm.images || []).filter((_, i) => i !== idx),
                            })
                          }
                          className="mt-1 text-[10px] text-rose-700 hover:underline"
                        >
                          Remove
                        </button>
                      </div>
                    ))}
                  </div>
                  <div className="grid gap-2 rounded-md border border-borderLight bg-canvas p-3 sm:grid-cols-3">
                    <input
                      placeholder="Image URL (e.g. /images/...)"
                      value={newImgUrl}
                      onChange={(e) => setNewImgUrl(e.target.value)}
                      className="adm-input text-xs"
                    />
                    <input
                      placeholder="Alt text (required to publish)"
                      value={newImgAlt}
                      onChange={(e) => setNewImgAlt(e.target.value)}
                      className="adm-input text-xs"
                    />
                    <button
                      type="button"
                      onClick={() => {
                        if (!newImgUrl.trim() || !newImgAlt.trim()) {
                          toast("Both image URL and alt text are required", "error");
                          return;
                        }
                        setEditForm({
                          ...editForm,
                          images: [
                            ...(editForm.images || []),
                            { id: `tmp-${Date.now()}`, url: newImgUrl.trim(), alt_text: newImgAlt.trim() },
                          ],
                        });
                        setNewImgUrl("");
                        setNewImgAlt("");
                      }}
                      className="adm-btn-secondary text-xs"
                    >
                      Add Image
                    </button>
                  </div>
                </div>
              )}
              {tab === "specs" && (
                <div>
                  <label className="adm-label">Material Summary</label>
                  <input value={editForm.material || ""} onChange={(e) => setEditForm({ ...editForm, material: e.target.value })} className="adm-input" />
                </div>
              )}
              {tab === "care" && (
                <div>
                  <label className="adm-label">Care Instructions</label>
                  <textarea rows={4} value={editForm.care_text || ""} onChange={(e) => setEditForm({ ...editForm, care_text: e.target.value })} className="adm-input" />
                </div>
              )}
              {tab === "certification" && (
                <div className="space-y-3">
                  <p className="text-xs text-muted">Only verified records can be linked to products (PRD 34.6).</p>
                  <select
                    value={editForm.certification_id || ""}
                    onChange={(e) => setEditForm({ ...editForm, certification_id: e.target.value })}
                    className="adm-input"
                  >
                    <option value="">— Select verified certificate to link —</option>
                    {certs.filter((c) => c.status === "verified").map((c) => (
                      <option key={c.id} value={c.id}>{c.number} (Expires: {c.expires_at})</option>
                    ))}
                  </select>
                </div>
              )}
              {tab === "seo" && (
                <div className="space-y-4">
                  <div>
                    <label className="adm-label">SEO Title (max 70)</label>
                    <input value={editForm.seo_title || ""} onChange={(e) => setEditForm({ ...editForm, seo_title: e.target.value })} className="adm-input" />
                  </div>
                  <div>
                    <label className="adm-label">SEO Description (max 160)</label>
                    <textarea rows={2} value={editForm.seo_description || ""} onChange={(e) => setEditForm({ ...editForm, seo_description: e.target.value })} className="adm-input" />
                  </div>
                </div>
              )}
              {tab === "history" && (
                <p className="text-xs text-muted">All price and status changes are recorded in the immutable Audit Log and PriceHistory ledger.</p>
              )}
            </div>
            <div className="flex justify-end gap-2 border-t border-borderLight px-6 py-4">
              <button onClick={() => setEditing(null)} className="adm-btn-secondary">Close</button>
              <button onClick={handleSaveEdit} className="adm-btn-primary">Save Changes</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
