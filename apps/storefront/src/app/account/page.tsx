"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Package, MapPin, Heart, User, LogOut, Trash2, FileText, RotateCcw } from "lucide-react";
import { useStore } from "@/components/StoreProvider";
import { apiFetch, ApiError } from "@/lib/api";
import { formatMoney, formatStatusLabel } from "@/lib/money";
import type { OrderDetail, ProductCardData } from "@/lib/types";
import { ProductCard } from "@/components/ProductCard";

interface AddressItem {
  id: string;
  label: string;
  recipient_name: string;
  phone: string;
  line1: string;
  line2: string;
  city: string;
  region: string;
  postal_code: string;
  country: string;
  is_default: boolean;
}

function AccountInner() {
  const router = useRouter();
  const sp = useSearchParams();
  const { customer, setCustomer, logout, toast, country } = useStore();
  const [tab, setTab] = useState(sp.get("tab") || "orders");
  const [orders, setOrders] = useState<OrderDetail[]>([]);
  const [addresses, setAddresses] = useState<AddressItem[]>([]);
  const [wishlist, setWishlist] = useState<ProductCardData[]>([]);
  const [returnTarget, setReturnTarget] = useState<OrderDetail | null>(null);
  const [returnReason, setReturnReason] = useState("wrong_size");
  const [returnComment, setReturnComment] = useState("");
  const [returnPhotos, setReturnPhotos] = useState<string[]>([]);
  const [uploadingPhoto, setUploadingPhoto] = useState(false);
  const [newAddr, setNewAddr] = useState({ label: "Home", recipient_name: "", phone: "", line1: "", city: "", region: "", postal_code: "", country: "IN" });
  const [showAddrForm, setShowAddrForm] = useState(false);
  const [profileForm, setProfileForm] = useState({ full_name: "", phone: "", marketing_consent: false, whatsapp_consent: false });

  useEffect(() => {
    if (customer) {
      setProfileForm({
        full_name: customer.full_name,
        phone: customer.phone || "",
        marketing_consent: customer.marketing_consent,
        whatsapp_consent: customer.whatsapp_consent,
      });
      apiFetch<{ items: OrderDetail[] }>("/me/orders/").then((r) => setOrders(r.items)).catch(() => null);
      apiFetch<{ items: AddressItem[] }>("/me/addresses/").then((r) => setAddresses(r.items)).catch(() => null);
      apiFetch<{ items: ProductCardData[] }>(`/me/wishlist/?country=${country}`).then((r) => setWishlist(r.items)).catch(() => null);
    }
  }, [customer, country]);

  if (!customer) {
    return (
      <div className="container-editorial py-24 text-center">
        <h1 className="font-serif text-4xl text-forest">Your Account</h1>
        <p className="mt-3 text-sm text-muted">Please sign in to view your orders, saved addresses, and wishlist.</p>
        <Link href="/login" className="btn-primary mt-8">Sign In</Link>
      </div>
    );
  }

  const handleCancelOrder = async (orderId: string) => {
    try {
      const updated = await apiFetch<OrderDetail>(`/orders/${orderId}/cancel/`, {
        method: "POST",
        body: JSON.stringify({ reason: "Cancelled by customer" }),
      });
      setOrders((prev) => prev.map((o) => (o.id === orderId ? updated : o)));
      toast("Order cancelled. Refund initiated if payment was captured.");
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Could not cancel order.", "error");
    }
  };

  const handleReturnPhotoUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadingPhoto(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await apiFetch<{ url: string }>("/uploads/", { method: "POST", body: fd });
      setReturnPhotos((prev) => [...prev.slice(0, 2), res.url]);
      toast("Photo uploaded");
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Upload failed.", "error");
    } finally {
      setUploadingPhoto(false);
    }
  };

  const handleReturnSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!returnTarget) return;
    try {
      const firstItem = returnTarget.items[0];
      await apiFetch("/returns/", {
        method: "POST",
        body: JSON.stringify({
          order_id: returnTarget.id,
          items: [{ order_item_id: firstItem.id, quantity: 1 }],
          reason: returnReason,
          comment: returnComment,
          photos: returnPhotos,
        }),
      });
      toast("Return request submitted!");
      setReturnTarget(null);
      setReturnComment("");
      setReturnPhotos([]);
      const refreshed = await apiFetch<{ items: OrderDetail[] }>("/me/orders/");
      setOrders(refreshed.items);
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Return not eligible.", "error");
    }
  };

  const handleAddAddress = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch("/me/addresses/", { method: "POST", body: JSON.stringify({ ...newAddr, is_default: true }) });
      const res = await apiFetch<{ items: AddressItem[] }>("/me/addresses/");
      setAddresses(res.items);
      setShowAddrForm(false);
      toast("Address saved");
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Could not save address.", "error");
    }
  };

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const updated = await apiFetch<typeof customer>("/me/", { method: "PATCH", body: JSON.stringify(profileForm) });
      setCustomer(updated);
      toast("Profile & consent preferences updated");
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Update failed.", "error");
    }
  };

  const handlePrivacyReq = async (type: "export" | "deletion") => {
    try {
      await apiFetch("/me/privacy-requests/", { method: "POST", body: JSON.stringify({ type }) });
      toast(type === "export" ? "Data export request logged." : "Account deletion request queued.");
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Request failed.", "error");
    }
  };

  return (
    <div className="container-editorial py-12 lg:py-16">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-beige pb-6">
        <div>
          <p className="section-eyebrow">Welcome back</p>
          <h1 className="mt-1 font-serif text-4xl font-normal text-forest">{customer.full_name}</h1>
          <p className="mt-1 text-xs text-muted">{customer.email}</p>
        </div>
        <button
          onClick={async () => {
            await logout();
            router.push("/");
          }}
          className="btn-secondary px-4 py-2"
        >
          <LogOut className="h-3.5 w-3.5" /> Sign Out
        </button>
      </div>

      <div className="mt-10 grid gap-10 lg:grid-cols-12">
        {/* Nav Tabs */}
        <aside className="flex flex-wrap gap-2 lg:col-span-3 lg:flex-col">
          {[
            { id: "orders", label: "My Orders", icon: Package },
            { id: "addresses", label: "Addresses", icon: MapPin },
            { id: "wishlist", label: "Wishlist", icon: Heart },
            { id: "profile", label: "Profile & Privacy", icon: User },
          ].map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              onClick={() => setTab(id)}
              className={`inline-flex items-center gap-2.5 rounded-sm px-4 py-2.5 text-left text-xs font-medium uppercase tracking-wider transition-colors ${
                tab === id ? "bg-forest text-ivory" : "text-ink hover:bg-sage-soft/60"
              }`}
            >
              <Icon className="h-4 w-4" strokeWidth={1.6} /> {label}
            </button>
          ))}
        </aside>

        {/* Tab Content */}
        <div className="lg:col-span-9">
          {tab === "orders" && (
            <div className="space-y-4">
              <h2 className="font-serif text-2xl text-forest">Order History</h2>
              {orders.length === 0 ? (
                <div className="rounded-sm border border-beige bg-surface p-10 text-center text-sm text-muted">
                  You haven&apos;t placed an order yet.
                  <div className="mt-4"><Link href="/shop" className="btn-primary">Start Shopping</Link></div>
                </div>
              ) : (
                orders.map((order) => (
                  <div key={order.id} className="rounded-sm border border-beige bg-surface p-6">
                    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-beige/70 pb-3">
                      <div>
                        <p className="font-mono text-sm font-medium text-forest">{order.number}</p>
                        <p className="text-xs text-muted">{new Date(order.placed_at).toLocaleDateString()} · {order.items.length} line(s)</p>
                      </div>
                      <div className="flex items-center gap-3">
                        <span className="rounded-sm bg-sage-soft px-2.5 py-1 text-[10px] font-medium uppercase tracking-wider text-forest">
                          {formatStatusLabel(order.status)}
                        </span>
                        <span className="text-sm font-medium text-ink">{formatMoney(order.total_minor, order.currency)}</span>
                      </div>
                    </div>
                    <div className="mt-3 space-y-1.5 text-xs text-ink/80">
                      {order.items.map((it) => (
                        <p key={it.id}>{it.name} ({it.colour}, {it.size}) × {it.quantity}</p>
                      ))}
                    </div>
                    <div className="mt-4 flex flex-wrap gap-3">
                      <Link href={`/track/${order.number}?email=${encodeURIComponent(order.email)}`} className="btn-secondary px-3 py-1.5 text-[11px]">
                        Track Order
                      </Link>
                      <a
                        href={`/api/v1/orders/${order.number}/packing-slip/?email=${encodeURIComponent(order.email)}`}
                        target="_blank"
                        rel="noreferrer"
                        className="btn-secondary px-3 py-1.5 text-[11px]"
                      >
                        <FileText className="h-3.5 w-3.5" /> Slip PDF
                      </a>
                      {order.can_cancel && (
                        <button onClick={() => handleCancelOrder(order.id)} className="btn-secondary px-3 py-1.5 text-[11px] text-amber-900">
                          Cancel Order
                        </button>
                      )}
                      {order.can_return && (
                        <button onClick={() => setReturnTarget(order)} className="btn-secondary px-3 py-1.5 text-[11px]">
                          <RotateCcw className="h-3.5 w-3.5" /> Request Return
                        </button>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {tab === "addresses" && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="font-serif text-2xl text-forest">Saved Addresses</h2>
                <button onClick={() => setShowAddrForm((v) => !v)} className="btn-secondary px-4 py-2">
                  {showAddrForm ? "Cancel" : "Add Address"}
                </button>
              </div>
              {showAddrForm && (
                <form onSubmit={handleAddAddress} className="grid gap-3 rounded-sm border border-beige bg-surface p-5 sm:grid-cols-2">
                  <input required placeholder="Label (Home/Work)" value={newAddr.label} onChange={(e) => setNewAddr({ ...newAddr, label: e.target.value })} className="input-editorial" />
                  <input required placeholder="Recipient Name" value={newAddr.recipient_name} onChange={(e) => setNewAddr({ ...newAddr, recipient_name: e.target.value })} className="input-editorial" />
                  <input required placeholder="Phone (+91...)" value={newAddr.phone} onChange={(e) => setNewAddr({ ...newAddr, phone: e.target.value })} className="input-editorial" />
                  <input required placeholder="Postal Code" value={newAddr.postal_code} onChange={(e) => setNewAddr({ ...newAddr, postal_code: e.target.value })} className="input-editorial" />
                  <input required placeholder="Street Address" value={newAddr.line1} onChange={(e) => setNewAddr({ ...newAddr, line1: e.target.value })} className="input-editorial sm:col-span-2" />
                  <input required placeholder="City" value={newAddr.city} onChange={(e) => setNewAddr({ ...newAddr, city: e.target.value })} className="input-editorial" />
                  <input placeholder="State / Region" value={newAddr.region} onChange={(e) => setNewAddr({ ...newAddr, region: e.target.value })} className="input-editorial" />
                  <button type="submit" className="btn-primary sm:col-span-2">Save Address</button>
                </form>
              )}
              <div className="grid gap-4 sm:grid-cols-2">
                {addresses.map((a) => (
                  <div key={a.id} className="rounded-sm border border-beige bg-surface p-5 text-sm">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-medium uppercase tracking-wider text-forest">{a.label}</span>
                      {a.is_default && <span className="rounded-sm bg-sage-soft px-2 py-0.5 text-[10px] text-forest">Default</span>}
                    </div>
                    <p className="mt-2 font-medium text-ink">{a.recipient_name}</p>
                    <p className="mt-1 text-xs text-muted">{a.line1}{a.line2 ? `, ${a.line2}` : ""}</p>
                    <p className="text-xs text-muted">{a.city}, {a.region} {a.postal_code}, {a.country}</p>
                    <p className="mt-1 text-xs text-muted">{a.phone}</p>
                    <button
                      onClick={async () => {
                        await apiFetch(`/me/addresses/${a.id}/`, { method: "DELETE" });
                        setAddresses((prev) => prev.filter((x) => x.id !== a.id));
                      }}
                      className="mt-3 inline-flex items-center gap-1 text-[11px] text-muted hover:text-ink"
                    >
                      <Trash2 className="h-3 w-3" /> Delete
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}

          {tab === "wishlist" && (
            <div>
              <h2 className="mb-4 font-serif text-2xl text-forest">Saved Wishlist</h2>
              {wishlist.length === 0 ? (
                <p className="rounded-sm border border-beige bg-surface p-8 text-center text-sm text-muted">No saved items yet.</p>
              ) : (
                <div className="grid grid-cols-2 gap-5 sm:grid-cols-3">
                  {wishlist.map((p) => <ProductCard key={p.id} product={p} />)}
                </div>
              )}
            </div>
          )}

          {tab === "profile" && (
            <div className="space-y-6">
              <form onSubmit={handleSaveProfile} className="space-y-4 rounded-sm border border-beige bg-surface p-6">
                <h2 className="font-serif text-2xl text-forest">Profile & Communication Preferences</h2>
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <label className="label-editorial">Full Name</label>
                    <input value={profileForm.full_name} onChange={(e) => setProfileForm({ ...profileForm, full_name: e.target.value })} className="input-editorial" />
                  </div>
                  <div>
                    <label className="label-editorial">Phone</label>
                    <input value={profileForm.phone} onChange={(e) => setProfileForm({ ...profileForm, phone: e.target.value })} className="input-editorial" />
                  </div>
                </div>
                <label className="flex items-center gap-2 text-xs text-ink">
                  <input type="checkbox" checked={profileForm.marketing_consent} onChange={(e) => setProfileForm({ ...profileForm, marketing_consent: e.target.checked })} className="accent-forest" />
                  Email updates & care guides consent
                </label>
                <label className="flex items-center gap-2 text-xs text-ink">
                  <input type="checkbox" checked={profileForm.whatsapp_consent} onChange={(e) => setProfileForm({ ...profileForm, whatsapp_consent: e.target.checked })} className="accent-forest" />
                  WhatsApp order status updates (opt-in required by policy)
                </label>
                <button type="submit" className="btn-primary">Save Preferences</button>
              </form>

              <div className="rounded-sm border border-beige bg-surface p-6">
                <h3 className="font-serif text-xl text-forest">Data & Privacy Requests</h3>
                <p className="mt-1 text-xs text-muted">Request a copy of your personal data or request anonymisation/deletion (legal tax records retained).</p>
                <div className="mt-4 flex flex-wrap gap-3">
                  <button onClick={() => handlePrivacyReq("export")} className="btn-secondary">Request Data Export</button>
                  <button onClick={() => handlePrivacyReq("deletion")} className="btn-secondary text-amber-900">Request Account Deletion</button>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Return Modal */}
      {returnTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/50 p-4">
          <form onSubmit={handleReturnSubmit} className="w-full max-w-md space-y-4 rounded-sm bg-ivory p-6 shadow-xl">
            <h2 className="font-serif text-2xl text-forest">Request Return ({returnTarget.number})</h2>
            <div>
              <label className="label-editorial">Reason</label>
              <select value={returnReason} onChange={(e) => setReturnReason(e.target.value)} className="input-editorial">
                <option value="wrong_size">Size Exchange / Wrong Size</option>
                <option value="change_of_mind">Changed My Mind</option>
                <option value="wrong_item">Wrong Item Received</option>
                <option value="defect">Defect (requires photo)</option>
              </select>
            </div>
            <div>
              <label className="label-editorial">Notes</label>
              <textarea rows={3} value={returnComment} onChange={(e) => setReturnComment(e.target.value)} className="input-editorial" placeholder="Tell us briefly about the return..." />
            </div>
            <div>
              <label className="label-editorial">
                Photos {returnReason === "defect" ? "(Required: 1–3 JPG/PNG/WebP)" : "(Optional)"}
              </label>
              <input type="file" accept="image/jpeg,image/png,image/webp" onChange={handleReturnPhotoUpload} disabled={uploadingPhoto || returnPhotos.length >= 3} className="block w-full text-xs text-muted" />
              {uploadingPhoto && <p className="mt-1 text-xs text-sage">Uploading...</p>}
              {returnPhotos.length > 0 && (
                <p className="mt-1 text-xs text-sage">{returnPhotos.length} photo(s) attached</p>
              )}
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => { setReturnTarget(null); setReturnPhotos([]); }} className="btn-secondary">Cancel</button>
              <button type="submit" className="btn-primary">Submit Request</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}

export default function AccountPage() {
  return (
    <Suspense fallback={<div className="container-editorial py-24 text-center text-sm text-muted">Loading account...</div>}>
      <AccountInner />
    </Suspense>
  );
}
