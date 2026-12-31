"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  Plus,
  ShieldCheck,
  AlertCircle,
  X,
  Copy,
  Archive,
  Search,
  Upload,
  Loader2,
  RefreshCw,
  Trash2,
} from "lucide-react";
import { adminFetch, AdminApiError } from "@/lib/api";
import { badgeClass, fmtMoney, fmtStatus } from "@/lib/format";
import { useAdmin } from "@/components/AdminProvider";

interface ProductVariant {
  id?: string;
  sku: string;
  size: string;
  colour: string;
  colour_hex?: string;
  price_minor: number;
  compare_at_minor?: number | null;
  currency?: string;
  weight_g: number;
  barcode?: string;
  low_stock_threshold?: number;
  status?: string;
  available_stock?: number;
  initial_stock?: number;
}

interface VariantDraft {
  id?: string;
  sku: string;
  size: string;
  colour: string;
  price_inr: string;
  compare_at_inr: string;
  weight_g: string;
  barcode: string;
  low_stock_threshold: string;
  status: string;
  available_stock?: number;
  initial_stock: string;
}

interface PriceHistoryItem {
  sku: string;
  old_price_minor: number;
  new_price_minor: number;
  currency: string;
  changed_by: string;
  at: string;
}

interface AdminProduct {
  id: string;
  name: string;
  slug: string;
  category_id: string;
  category_name: string;
  supplier_id: string | null;
  supplier_name: string;
  short_description: string;
  description: string;
  material: string;
  care_text: string;
  packaging_notes: string;
  is_featured: boolean;
  is_bestseller: boolean;
  seo_title: string;
  seo_description: string;
  status: string;
  image: string;
  variants_count: number;
  available_stock: number;
  price_min_minor: number;
  variants: ProductVariant[];
  images: { id: string; url: string; alt_text: string }[];
  certifications: { id: string; number: string; status: string; expires_at: string; valid_for_display: boolean }[];
  publish_checks_failing: string[];
  has_orders: boolean;
  price_history?: PriceHistoryItem[];
}

interface SupplierItem {
  id: string;
  name: string;
  country: string;
  status: string;
}

interface CertItem {
  id: string;
  number: string;
  status: string;
  expires_at: string;
  valid_for_display: boolean;
}

const minorToInrInput = (minor?: number | null): string =>
  minor !== null && minor !== undefined ? String(minor / 100) : "";

const inrInputToMinor = (val: string): number => {
  const num = Number(val);
  if (!Number.isFinite(num) || num < 0) return 0;
  return Math.round(num * 100);
};

const toVariantDraft = (v: ProductVariant): VariantDraft => ({
  id: v.id,
  sku: v.sku,
  size: v.size || "ONE",
  colour: v.colour || "Ivory",
  price_inr: minorToInrInput(v.price_minor),
  compare_at_inr: minorToInrInput(v.compare_at_minor),
  weight_g: String(v.weight_g ?? 200),
  barcode: v.barcode || "",
  low_stock_threshold: String(v.low_stock_threshold ?? 5),
  status: v.status || "active",
  available_stock: v.available_stock,
  initial_stock: "0",
});

const emptyNewVariant = (): VariantDraft => ({
  sku: "",
  size: "ONE",
  colour: "Ivory",
  price_inr: "799",
  compare_at_inr: "",
  weight_g: "200",
  barcode: "",
  low_stock_threshold: "5",
  status: "active",
  initial_stock: "10",
});

export default function AdminProductsPage() {
  const { toast } = useAdmin();
  const [products, setProducts] = useState<AdminProduct[]>([]);
  const [categories, setCategories] = useState<{ id: string; name: string }[]>([]);
  const [suppliers, setSuppliers] = useState<SupplierItem[]>([]);
  const [certs, setCerts] = useState<CertItem[]>([]);

  // Search & status filters
  const [searchInput, setSearchInput] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  // List state
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");

  // Create modal state
  const [creating, setCreating] = useState(false);
  const [createBusy, setCreateBusy] = useState(false);
  const [createError, setCreateError] = useState("");
  const [newForm, setNewForm] = useState({
    name: "",
    category_id: "",
    supplier_id: "",
    description: "",
    care_text: "",
    material: "",
    sku: "OMD-SWD-NEW-IVR-ONE",
    size: "ONE",
    colour: "Ivory",
    price_inr: "799",
    compare_at_inr: "",
    weight_g: "200",
    barcode: "",
    low_stock_threshold: "5",
    initial_stock: "10",
  });

  // Edit modal state
  const editRequestIdRef = useRef(0);
  const [editing, setEditing] = useState<AdminProduct | null>(null);
  const [editLoading, setEditLoading] = useState(false);
  const [saveBusy, setSaveBusy] = useState(false);
  const [editError, setEditError] = useState("");
  const [tab, setTab] = useState("general");
  const [editForm, setEditForm] = useState<Partial<AdminProduct> & { certification_id?: string }>({});
  const [variantDrafts, setVariantDrafts] = useState<VariantDraft[]>([]);
  const [priceHistory, setPriceHistory] = useState<PriceHistoryItem[]>([]);

  // Image upload & URL state
  const [newImgUrl, setNewImgUrl] = useState("");
  const [newImgAlt, setNewImgAlt] = useState("");
  const [uploadAlt, setUploadAlt] = useState("");
  const [uploadingImg, setUploadingImg] = useState(false);
  const [uploadError, setUploadError] = useState("");

  // Debounce search query
  useEffect(() => {
    const t = setTimeout(() => setSearchQuery(searchInput.trim()), 250);
    return () => clearTimeout(t);
  }, [searchInput]);

  const loadProducts = useCallback(async () => {
    setLoading(true);
    setLoadError("");
    try {
      const params = new URLSearchParams();
      if (searchQuery) params.set("q", searchQuery);
      if (statusFilter) params.set("status", statusFilter);
      const qs = params.toString();
      const res = await adminFetch<{ items: AdminProduct[] }>(`/products/${qs ? `?${qs}` : ""}`);
      setProducts(res.items || []);
    } catch (err) {
      setLoadError(err instanceof AdminApiError ? err.message : "Failed to load products.");
    } finally {
      setLoading(false);
    }
  }, [searchQuery, statusFilter]);

  const loadMeta = useCallback(async () => {
    try {
      const [c, ct, s] = await Promise.all([
        adminFetch<{ items: { id: string; name: string }[] }>("/categories/"),
        adminFetch<{ items: CertItem[] }>("/certifications/").catch(() => ({ items: [] as CertItem[] })),
        adminFetch<{ items: SupplierItem[] }>("/suppliers/").catch(() => ({ items: [] as SupplierItem[] })),
      ]);
      setCategories(c.items || []);
      setCerts(ct.items || []);
      setSuppliers(s.items || []);
      if (c.items?.[0]) setNewForm((f) => ({ ...f, category_id: f.category_id || c.items[0].id }));
    } catch (err) {
      toast(err instanceof AdminApiError ? err.message : "Failed to load product metadata", "error");
    }
  }, [toast]);

  useEffect(() => {
    loadMeta();
  }, [loadMeta]);

  useEffect(() => {
    loadProducts();
  }, [loadProducts]);

  const closeEditModal = () => {
    editRequestIdRef.current += 1;
    setEditing(null);
    setEditLoading(false);
  };

  const openEditModal = async (p: AdminProduct) => {
    const reqId = ++editRequestIdRef.current;
    setEditing(p);
    setEditForm({ ...p, certification_id: "" });
    setVariantDrafts((p.variants || []).map(toVariantDraft));
    setPriceHistory([]);
    setEditError("");
    setUploadError("");
    setTab("general");
    setEditLoading(true);
    try {
      const full = await adminFetch<AdminProduct>(`/products/${p.id}/`);
      if (editRequestIdRef.current !== reqId) return;
      setEditing(full);
      setEditForm({ ...full, certification_id: "" });
      setVariantDrafts((full.variants || []).map(toVariantDraft));
      setPriceHistory(full.price_history || []);
    } catch (err) {
      if (editRequestIdRef.current !== reqId) return;
      setEditError(err instanceof AdminApiError ? err.message : "Could not load full product details.");
    } finally {
      if (editRequestIdRef.current === reqId) setEditLoading(false);
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreateError("");
    const priceMinor = inrInputToMinor(newForm.price_inr);
    if (priceMinor <= 0) {
      setCreateError("Price must be greater than ₹0.");
      return;
    }
    const compareAtMinor = newForm.compare_at_inr.trim() ? inrInputToMinor(newForm.compare_at_inr) : null;
    if (compareAtMinor !== null && compareAtMinor < priceMinor) {
      setCreateError("Compare-at price must be greater than or equal to price.");
      return;
    }

    setCreateBusy(true);
    try {
      await adminFetch("/products/", {
        method: "POST",
        body: JSON.stringify({
          name: newForm.name,
          category_id: newForm.category_id,
          supplier_id: newForm.supplier_id || null,
          description: newForm.description,
          care_text: newForm.care_text,
          material: newForm.material,
          variants: [
            {
              sku: newForm.sku.trim().toUpperCase(),
              size: newForm.size || "ONE",
              colour: newForm.colour || "Ivory",
              price_minor: priceMinor,
              compare_at_minor: compareAtMinor,
              weight_g: Math.max(1, Number(newForm.weight_g) || 200),
              barcode: newForm.barcode.trim(),
              low_stock_threshold: Math.max(0, Number(newForm.low_stock_threshold) || 5),
              initial_stock: Math.max(0, Number(newForm.initial_stock) || 0),
            },
          ],
        }),
      });
      toast("Product draft created");
      setCreating(false);
      setNewForm((f) => ({
        ...f,
        name: "",
        description: "",
        care_text: "",
        material: "",
        sku: "",
        compare_at_inr: "",
        barcode: "",
      }));
      loadProducts();
    } catch (err) {
      setCreateError(err instanceof AdminApiError ? err.message : "Failed to create product.");
    } finally {
      setCreateBusy(false);
    }
  };

  const handlePublish = async (p: AdminProduct) => {
    try {
      await adminFetch(`/products/${p.id}/`, { method: "PATCH", body: JSON.stringify({ status: "published" }) });
      toast(`Published ${p.name}`);
      loadProducts();
    } catch (err) {
      if (err instanceof AdminApiError) {
        const checks = (err.fields?.checks as string[]) || [];
        toast(checks[0] || err.message, "error");
      } else {
        toast("Publish failed", "error");
      }
    }
  };

  const handleImageFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setUploadError("");
    setUploadingImg(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("kind", "image");
      const res = await adminFetch<{ url: string; kind: string }>("/media/", {
        method: "POST",
        body: fd,
      });
      const fallbackAlt = file.name.replace(/\.[^.]+$/, "").replace(/[-_]+/g, " ").trim();
      setEditForm((prev) => ({
        ...prev,
        images: [
          ...(prev.images || []),
          { id: `tmp-${Date.now()}`, url: res.url, alt_text: uploadAlt.trim() || fallbackAlt },
        ],
      }));
      setUploadAlt("");
      toast("Image uploaded — click Save Changes to attach it");
    } catch (err) {
      setUploadError(err instanceof AdminApiError ? err.message : "Image upload failed.");
    } finally {
      setUploadingImg(false);
    }
  };

  const updateVariantField = (idx: number, field: keyof VariantDraft, value: string) => {
    setVariantDrafts((prev) => prev.map((v, i) => (i === idx ? { ...v, [field]: value } : v)));
  };

  const handleSaveEdit = async () => {
    if (!editing) return;
    setEditError("");

    const variantsPayload = [];
    for (const v of variantDrafts) {
      if (!v.sku.trim()) {
        setEditError("Every variant must have a SKU.");
        setTab("variants");
        return;
      }
      const priceMinor = inrInputToMinor(v.price_inr);
      if (priceMinor <= 0) {
        setEditError(`Variant ${v.sku}: price must be greater than ₹0.`);
        setTab("variants");
        return;
      }
      const compareMinor = v.compare_at_inr.trim() ? inrInputToMinor(v.compare_at_inr) : null;
      if (compareMinor !== null && compareMinor < priceMinor) {
        setEditError(`Variant ${v.sku}: compare-at price must be greater than or equal to price.`);
        setTab("variants");
        return;
      }
      variantsPayload.push({
        ...(v.id ? { id: v.id } : {}),
        sku: v.sku.trim().toUpperCase(),
        size: v.size.trim() || "ONE",
        colour: v.colour.trim() || "Ivory",
        price_minor: priceMinor,
        compare_at_minor: compareMinor,
        weight_g: Math.max(1, Number(v.weight_g) || 200),
        barcode: v.barcode.trim(),
        low_stock_threshold: Math.max(0, Number(v.low_stock_threshold) || 5),
        status: v.status || "active",
        ...(!v.id ? { initial_stock: Math.max(0, Number(v.initial_stock) || 0) } : {}),
      });
    }

    setSaveBusy(true);
    try {
      const updated = await adminFetch<AdminProduct>(`/products/${editing.id}/`, {
        method: "PATCH",
        body: JSON.stringify({
          name: editForm.name,
          category_id: editForm.category_id,
          supplier_id: editForm.supplier_id || null,
          description: editForm.description,
          material: editForm.material,
          care_text: editForm.care_text,
          is_featured: Boolean(editForm.is_featured),
          is_bestseller: Boolean(editForm.is_bestseller),
          seo_title: editForm.seo_title,
          seo_description: editForm.seo_description,
          images: (editForm.images || []).map((im) => ({ url: im.url, alt_text: im.alt_text })),
          variants: variantsPayload,
          certification_id: editForm.certification_id || undefined,
        }),
      });
      toast("Product updated");
      closeEditModal();
      setEditForm({ ...updated });
      loadProducts();
    } catch (err) {
      setEditError(err instanceof AdminApiError ? err.message : "Save failed.");
    } finally {
      setSaveBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-ink">Products</h1>
          <p className="text-xs text-muted">Mandatory publish checks prevent incomplete products from going live.</p>
        </div>
        <button
          onClick={() => {
            setCreateError("");
            setCreating(true);
          }}
          className="adm-btn-primary"
        >
          <Plus className="h-3.5 w-3.5" /> New Product Draft
        </button>
      </div>

      {/* Search & Status Filters */}
      <div className="adm-card flex flex-wrap items-center gap-3 p-3.5">
        <div className="relative min-w-[200px] flex-1 max-w-sm">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted" />
          <input
            type="search"
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            placeholder="Search by product name or SKU..."
            aria-label="Search products"
            className="adm-input py-1.5 pl-9 text-xs"
          />
        </div>
        <select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="adm-input w-44 py-1.5 text-xs"
        >
          <option value="">All Statuses</option>
          <option value="draft">Draft</option>
          <option value="published">Published</option>
          <option value="archived">Archived</option>
        </select>
        {(searchInput || statusFilter) && (
          <button
            type="button"
            onClick={() => {
              setSearchInput("");
              setSearchQuery("");
              setStatusFilter("");
            }}
            className="adm-btn-secondary py-1.5 text-xs"
          >
            Clear Filters
          </button>
        )}
      </div>

      {/* Error Banner */}
      {loadError && (
        <div className="flex items-center justify-between gap-3 rounded-md border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800">
          <span className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" /> {loadError}
          </span>
          <button onClick={loadProducts} className="inline-flex items-center gap-1 font-medium underline">
            <RefreshCw className="h-3 w-3" /> Retry
          </button>
        </div>
      )}

      {/* Products Table */}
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
              <tr>
                <td colSpan={8} className="adm-td py-10 text-center text-xs text-muted">
                  <Loader2 className="mr-2 inline h-4 w-4 animate-spin" /> Loading products...
                </td>
              </tr>
            ) : products.length === 0 ? (
              <tr>
                <td colSpan={8} className="adm-td py-10 text-center text-xs text-muted">
                  {searchQuery || statusFilter
                    ? "No products match your current search or status filter."
                    : "No products yet. Click \"New Product Draft\" to add your first item."}
                </td>
              </tr>
            ) : (
              products.map((p) => (
                <tr key={p.id} className="hover:bg-canvas/50">
                  <td className="adm-td">
                    <div className="flex items-center gap-3">
                      {p.image ? (
                        <img src={p.image} alt={p.name} className="h-10 w-8 rounded object-cover" />
                      ) : (
                        <div className="h-10 w-8 rounded bg-borderLight" />
                      )}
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
                        onClick={() => openEditModal(p)}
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
                          try {
                            await adminFetch(`/products/${p.id}/`, { method: "PATCH", body: JSON.stringify({ action: "duplicate" }) });
                            toast("Duplicated as draft");
                            loadProducts();
                          } catch (err) {
                            toast(err instanceof AdminApiError ? err.message : "Duplicate failed", "error");
                          }
                        }}
                        title="Duplicate"
                        className="rounded p-1 text-muted hover:bg-canvas hover:text-ink"
                      >
                        <Copy className="h-3.5 w-3.5" />
                      </button>
                      <button
                        onClick={async () => {
                          try {
                            await adminFetch(`/products/${p.id}/`, { method: "DELETE" });
                            toast(p.has_orders ? "Product archived (has orders)" : "Product removed");
                            loadProducts();
                          } catch (err) {
                            toast(err instanceof AdminApiError ? err.message : "Archive failed", "error");
                          }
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
          <form onSubmit={handleCreate} className="max-h-[90vh] w-full max-w-xl space-y-4 overflow-y-auto rounded-lg bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between border-b border-borderLight pb-3">
              <h2 className="text-base font-semibold">Create Product Draft</h2>
              <button type="button" onClick={() => setCreating(false)}><X className="h-4 w-4" /></button>
            </div>
            {createError && (
              <div className="rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">{createError}</div>
            )}
            <div>
              <label className="adm-label">Product Name *</label>
              <input required minLength={3} value={newForm.name} onChange={(e) => setNewForm({ ...newForm, name: e.target.value })} className="adm-input" />
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label className="adm-label">Category *</label>
                <select value={newForm.category_id} onChange={(e) => setNewForm({ ...newForm, category_id: e.target.value })} className="adm-input">
                  {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
              </div>
              <div>
                <label className="adm-label">Supplier (optional)</label>
                <select value={newForm.supplier_id} onChange={(e) => setNewForm({ ...newForm, supplier_id: e.target.value })} className="adm-input">
                  <option value="">— Unassigned —</option>
                  {suppliers.map((s) => <option key={s.id} value={s.id}>{s.name} ({s.country})</option>)}
                </select>
              </div>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div>
                <label className="adm-label">Initial SKU *</label>
                <input required value={newForm.sku} onChange={(e) => setNewForm({ ...newForm, sku: e.target.value.toUpperCase() })} className="adm-input font-mono text-xs" />
              </div>
              <div>
                <label className="adm-label">Size</label>
                <input value={newForm.size} onChange={(e) => setNewForm({ ...newForm, size: e.target.value })} className="adm-input text-xs" />
              </div>
              <div>
                <label className="adm-label">Colour</label>
                <input value={newForm.colour} onChange={(e) => setNewForm({ ...newForm, colour: e.target.value })} className="adm-input text-xs" />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div>
                <label className="adm-label">Price (₹ INR) *</label>
                <input type="number" step="0.01" min="0.01" required value={newForm.price_inr} onChange={(e) => setNewForm({ ...newForm, price_inr: e.target.value })} className="adm-input" />
              </div>
              <div>
                <label className="adm-label">Compare-at (₹)</label>
                <input type="number" step="0.01" min="0" value={newForm.compare_at_inr} onChange={(e) => setNewForm({ ...newForm, compare_at_inr: e.target.value })} className="adm-input" placeholder="Optional" />
              </div>
              <div>
                <label className="adm-label">Weight (g) *</label>
                <input type="number" min="1" required value={newForm.weight_g} onChange={(e) => setNewForm({ ...newForm, weight_g: e.target.value })} className="adm-input" />
              </div>
              <div>
                <label className="adm-label">Initial Stock</label>
                <input type="number" min="0" value={newForm.initial_stock} onChange={(e) => setNewForm({ ...newForm, initial_stock: e.target.value })} className="adm-input" />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="adm-label">Barcode</label>
                <input value={newForm.barcode} onChange={(e) => setNewForm({ ...newForm, barcode: e.target.value })} className="adm-input font-mono text-xs" placeholder="Optional" />
              </div>
              <div>
                <label className="adm-label">Low-Stock Threshold</label>
                <input type="number" min="0" value={newForm.low_stock_threshold} onChange={(e) => setNewForm({ ...newForm, low_stock_threshold: e.target.value })} className="adm-input" />
              </div>
            </div>
            <div>
              <label className="adm-label">Material Summary</label>
              <input value={newForm.material} onChange={(e) => setNewForm({ ...newForm, material: e.target.value })} className="adm-input" placeholder="e.g. 100% Organic Cotton Double-Gauze Muslin" />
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
              <button type="submit" disabled={createBusy} className="adm-btn-primary">
                {createBusy ? "Creating..." : "Create Draft"}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* 8-Tab Edit Modal (PRD 34.3) */}
      {editing && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <div className="flex max-h-[90vh] w-full max-w-4xl flex-col rounded-lg bg-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-borderLight px-6 py-4">
              <div>
                <h2 className="text-base font-semibold">{editing.name}</h2>
                <p className="text-xs text-muted">Status: {fmtStatus(editing.status)} · SKU count: {variantDrafts.length}</p>
              </div>
              <button onClick={closeEditModal} aria-label="Close modal"><X className="h-4 w-4" /></button>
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
              {editError && (
                <div className="mb-4 rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">{editError}</div>
              )}

              {editing.publish_checks_failing.length > 0 && (
                <div className="mb-4 rounded-md border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                  <p className="flex items-center gap-1.5 font-semibold">
                    <AlertCircle className="h-4 w-4" /> Publish checklist items pending:
                  </p>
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
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div>
                      <label className="adm-label">Category</label>
                      <select
                        value={editForm.category_id || ""}
                        onChange={(e) => setEditForm({ ...editForm, category_id: e.target.value })}
                        className="adm-input"
                      >
                        {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                      </select>
                    </div>
                    <div>
                      <label className="adm-label">Supplier</label>
                      <select
                        value={editForm.supplier_id || ""}
                        onChange={(e) => setEditForm({ ...editForm, supplier_id: e.target.value || null })}
                        className="adm-input"
                      >
                        <option value="">— Unassigned —</option>
                        {suppliers.map((s) => <option key={s.id} value={s.id}>{s.name} ({s.country})</option>)}
                      </select>
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-6 rounded-md border border-borderLight bg-canvas px-4 py-3 text-xs">
                    <label className="flex items-center gap-2 font-medium text-ink">
                      <input
                        type="checkbox"
                        checked={Boolean(editForm.is_featured)}
                        onChange={(e) => setEditForm({ ...editForm, is_featured: e.target.checked })}
                        className="accent-primary"
                      />
                      Featured Product
                    </label>
                    <label className="flex items-center gap-2 font-medium text-ink">
                      <input
                        type="checkbox"
                        checked={Boolean(editForm.is_bestseller)}
                        onChange={(e) => setEditForm({ ...editForm, is_bestseller: e.target.checked })}
                        className="accent-primary"
                      />
                      Bestseller
                    </label>
                  </div>
                  <div>
                    <label className="adm-label">Description (HTML sanitized on server)</label>
                    <textarea rows={4} value={editForm.description || ""} onChange={(e) => setEditForm({ ...editForm, description: e.target.value })} className="adm-input" />
                  </div>
                </div>
              )}

              {tab === "variants" && (
                <div className="space-y-4">
                  <div className="flex items-center justify-between">
                    <p className="text-xs text-muted">Prices are entered in INR (₹) and converted to minor units automatically. Price changes record in Price History.</p>
                    <button
                      type="button"
                      onClick={() => setVariantDrafts((prev) => [...prev, emptyNewVariant()])}
                      className="adm-btn-secondary shrink-0 px-3 py-1.5 text-xs"
                    >
                      <Plus className="h-3.5 w-3.5" /> Add Variant
                    </button>
                  </div>
                  <div className="space-y-3">
                    {variantDrafts.map((v, idx) => (
                      <div key={v.id || `new-${idx}`} className="rounded-md border border-borderLight bg-canvas/50 p-3.5">
                        <div className="mb-2 flex items-center justify-between">
                          <span className="font-mono text-[11px] font-semibold text-primary">
                            {v.id ? `Existing Variant · Stock: ${v.available_stock ?? 0}` : "New Variant (Save Changes to create)"}
                          </span>
                          {!v.id && (
                            <button
                              type="button"
                              onClick={() => setVariantDrafts((prev) => prev.filter((_, i) => i !== idx))}
                              className="inline-flex items-center gap-1 text-[11px] text-rose-700 hover:underline"
                            >
                              <Trash2 className="h-3 w-3" /> Remove
                            </button>
                          )}
                        </div>
                        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                          <div>
                            <label className="adm-label">SKU *</label>
                            <input
                              value={v.sku}
                              disabled={Boolean(v.id)}
                              onChange={(e) => updateVariantField(idx, "sku", e.target.value.toUpperCase())}
                              className="adm-input py-1.5 font-mono text-xs disabled:bg-borderLight/40"
                            />
                          </div>
                          <div>
                            <label className="adm-label">Colour</label>
                            <input value={v.colour} onChange={(e) => updateVariantField(idx, "colour", e.target.value)} className="adm-input py-1.5 text-xs" />
                          </div>
                          <div>
                            <label className="adm-label">Size</label>
                            <input value={v.size} onChange={(e) => updateVariantField(idx, "size", e.target.value)} className="adm-input py-1.5 text-xs" />
                          </div>
                          <div>
                            <label className="adm-label">Status</label>
                            <select value={v.status} onChange={(e) => updateVariantField(idx, "status", e.target.value)} className="adm-input py-1.5 text-xs">
                              <option value="active">Active</option>
                              <option value="inactive">Inactive</option>
                            </select>
                          </div>
                          <div>
                            <label className="adm-label">Price (₹ INR) *</label>
                            <input type="number" step="0.01" min="0.01" value={v.price_inr} onChange={(e) => updateVariantField(idx, "price_inr", e.target.value)} className="adm-input py-1.5 text-xs" />
                          </div>
                          <div>
                            <label className="adm-label">Compare-at (₹)</label>
                            <input type="number" step="0.01" min="0" value={v.compare_at_inr} onChange={(e) => updateVariantField(idx, "compare_at_inr", e.target.value)} className="adm-input py-1.5 text-xs" placeholder="Optional" />
                          </div>
                          <div>
                            <label className="adm-label">Weight (g)</label>
                            <input type="number" min="1" value={v.weight_g} onChange={(e) => updateVariantField(idx, "weight_g", e.target.value)} className="adm-input py-1.5 text-xs" />
                          </div>
                          <div>
                            <label className="adm-label">Low-Stock Threshold</label>
                            <input type="number" min="0" value={v.low_stock_threshold} onChange={(e) => updateVariantField(idx, "low_stock_threshold", e.target.value)} className="adm-input py-1.5 text-xs" />
                          </div>
                          <div className={v.id ? "col-span-2 sm:col-span-4" : "col-span-2"}>
                            <label className="adm-label">Barcode</label>
                            <input value={v.barcode} onChange={(e) => updateVariantField(idx, "barcode", e.target.value)} className="adm-input py-1.5 font-mono text-xs" placeholder="Optional EAN / UPC" />
                          </div>
                          {!v.id && (
                            <div className="col-span-2">
                              <label className="adm-label">Initial Stock</label>
                              <input type="number" min="0" value={v.initial_stock} onChange={(e) => updateVariantField(idx, "initial_stock", e.target.value)} className="adm-input py-1.5 text-xs" />
                            </div>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {tab === "images" && (
                <div className="space-y-5">
                  {/* Existing gallery */}
                  {(editForm.images || []).length === 0 ? (
                    <div className="rounded-md border border-dashed border-borderLight bg-canvas p-6 text-center text-xs text-muted">
                      No images attached yet. Upload a file or add an image URL below.
                    </div>
                  ) : (
                    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                      {(editForm.images || []).map((img, idx) => (
                        <div key={img.id || idx} className="rounded border border-borderLight p-2">
                          <img src={img.url} alt={img.alt_text} className="aspect-[3/4] w-full rounded object-cover" />
                          <p className="mt-1.5 truncate text-[10px] text-muted">{img.alt_text || "No alt text"}</p>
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
                  )}

                  {/* Real File Upload -> POST /api/v1/admin/media/ */}
                  <div className="space-y-2 rounded-md border border-borderLight bg-canvas p-3.5">
                    <p className="text-xs font-semibold text-ink">Upload Image File (max 8 MB)</p>
                    <div className="flex flex-wrap items-center gap-2">
                      <input
                        placeholder="Alt text for uploaded image (optional)"
                        value={uploadAlt}
                        onChange={(e) => setUploadAlt(e.target.value)}
                        className="adm-input min-w-[180px] flex-1 py-1.5 text-xs"
                      />
                      <label className={`adm-btn-primary cursor-pointer py-1.5 text-xs ${uploadingImg ? "opacity-60 pointer-events-none" : ""}`}>
                        {uploadingImg ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Upload className="h-3.5 w-3.5" />}
                        {uploadingImg ? "Uploading..." : "Choose File"}
                        <input
                          type="file"
                          accept="image/jpeg,image/png,image/webp"
                          onChange={handleImageFileUpload}
                          className="hidden"
                        />
                      </label>
                    </div>
                    {uploadError && <p className="text-[11px] text-rose-700">{uploadError}</p>}
                  </div>

                  {/* Preserved Manual Image URL Entry */}
                  <div className="space-y-2 rounded-md border border-borderLight bg-canvas p-3.5">
                    <p className="text-xs font-semibold text-ink">Or Add by Image URL</p>
                    <div className="grid gap-2 sm:grid-cols-3">
                      <input
                        placeholder="Image URL (e.g. /images/...)"
                        value={newImgUrl}
                        onChange={(e) => setNewImgUrl(e.target.value)}
                        className="adm-input py-1.5 text-xs"
                      />
                      <input
                        placeholder="Alt text (required to publish)"
                        value={newImgAlt}
                        onChange={(e) => setNewImgAlt(e.target.value)}
                        className="adm-input py-1.5 text-xs"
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
                        className="adm-btn-secondary py-1.5 text-xs"
                      >
                        Add Image URL
                      </button>
                    </div>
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
                <div className="space-y-3">
                  <p className="text-xs text-muted">Live variant price change history from the immutable PriceHistory ledger.</p>
                  {editLoading ? (
                    <p className="py-6 text-center text-xs text-muted">
                      <Loader2 className="mr-2 inline h-4 w-4 animate-spin" /> Loading history...
                    </p>
                  ) : priceHistory.length === 0 ? (
                    <div className="rounded-md border border-dashed border-borderLight bg-canvas p-6 text-center text-xs text-muted">
                      No price changes recorded yet for this product.
                    </div>
                  ) : (
                    <div className="overflow-x-auto rounded-md border border-borderLight">
                      <table className="w-full text-left text-xs">
                        <thead className="border-b border-borderLight bg-canvas text-muted">
                          <tr>
                            <th className="px-3 py-2">Date</th>
                            <th className="px-3 py-2">SKU</th>
                            <th className="px-3 py-2">Old Price</th>
                            <th className="px-3 py-2">New Price</th>
                            <th className="px-3 py-2">Changed By</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-borderLight">
                          {priceHistory.map((h, i) => (
                            <tr key={`${h.sku}-${h.at}-${i}`}>
                              <td className="px-3 py-2 text-muted">{new Date(h.at).toLocaleString()}</td>
                              <td className="px-3 py-2 font-mono">{h.sku}</td>
                              <td className="px-3 py-2 text-muted">{fmtMoney(h.old_price_minor, h.currency)}</td>
                              <td className="px-3 py-2 font-medium text-primary">{fmtMoney(h.new_price_minor, h.currency)}</td>
                              <td className="px-3 py-2">{h.changed_by}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              )}
            </div>

            <div className="flex justify-end gap-2 border-t border-borderLight px-6 py-4">
              <button onClick={closeEditModal} className="adm-btn-secondary">Close</button>
              <button onClick={handleSaveEdit} disabled={saveBusy} className="adm-btn-primary">
                {saveBusy ? "Saving..." : "Save Changes"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
