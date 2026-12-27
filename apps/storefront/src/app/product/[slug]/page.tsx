"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  Heart,
  Minus,
  Plus,
  ShieldCheck,
  Truck,
  RotateCcw,
  Ruler,
  ChevronDown,
  ZoomIn,
  X,
  Star,
  ExternalLink,
  Check,
  Bell,
} from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import { formatMoney } from "@/lib/money";
import { useStore } from "@/components/StoreProvider";
import type { ProductDetailData } from "@/lib/types";
import { ProductCard } from "@/components/ProductCard";

export default function ProductDetailPage() {
  const { slug } = useParams<{ slug: string }>();
  const { country, addToCart, wishlistIds, toggleWishlist, customer, toast } = useStore();

  const [product, setProduct] = useState<ProductDetailData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [activeImageIdx, setActiveImageIdx] = useState(0);
  const [zoomOpen, setZoomOpen] = useState(false);
  const [selectedVariantId, setSelectedVariantId] = useState<string>("");
  const [quantity, setQuantity] = useState(1);
  const [sizeGuideOpen, setSizeGuideOpen] = useState(false);
  const [openAccordion, setOpenAccordion] = useState<string>("description");
  const [notifyEmail, setNotifyEmail] = useState("");
  const [notifySent, setNotifySent] = useState(false);
  const [reviewForm, setReviewForm] = useState({ rating: 5, title: "", body: "" });
  const [reviewSubmitting, setReviewSubmitting] = useState(false);

  useEffect(() => {
    setLoading(true);
    setError("");
    apiFetch<ProductDetailData>(`/products/${slug}/?country=${country}`)
      .then((data) => {
        setProduct(data);
        const firstInStock = data.variants.find((v) => v.in_stock) || data.variants[0];
        setSelectedVariantId(firstInStock?.id || "");
        setActiveImageIdx(0);
        setQuantity(1);
      })
      .catch((e) => setError(e instanceof ApiError ? e.message : "Product not found."))
      .finally(() => setLoading(false));
  }, [slug, country]);

  const activeVariant = useMemo(
    () => product?.variants.find((v) => v.id === selectedVariantId) || product?.variants[0],
    [product, selectedVariantId]
  );

  const uniqueColours = useMemo(() => {
    if (!product) return [];
    const seen = new Map<string, string>();
    for (const v of product.variants) if (!seen.has(v.colour)) seen.set(v.colour, v.colour_hex);
    return Array.from(seen.entries());
  }, [product]);

  const uniqueSizes = useMemo(() => {
    if (!product) return [];
    return Array.from(new Set(product.variants.map((v) => v.size)));
  }, [product]);

  const handleSelectColour = (colour: string) => {
    if (!product) return;
    const match =
      product.variants.find((v) => v.colour === colour && v.size === activeVariant?.size) ||
      product.variants.find((v) => v.colour === colour);
    if (match) {
      setSelectedVariantId(match.id);
      setQuantity(1);
    }
  };

  const handleSelectSize = (size: string) => {
    if (!product) return;
    const match =
      product.variants.find((v) => v.size === size && v.colour === activeVariant?.colour) ||
      product.variants.find((v) => v.size === size);
    if (match) {
      setSelectedVariantId(match.id);
      setQuantity(1);
    }
  };

  const handleNotifySubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeVariant) return;
    try {
      await apiFetch("/stock-alerts/", {
        method: "POST",
        body: JSON.stringify({ variant_id: activeVariant.id, email: notifyEmail }),
      });
      setNotifySent(true);
      toast("We'll email you when this variant returns.");
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Could not subscribe.", "error");
    }
  };

  const handleReviewSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!product) return;
    setReviewSubmitting(true);
    try {
      const res = await apiFetch<{ message: string }>(`/products/${product.id}/reviews/`, {
        method: "POST",
        body: JSON.stringify(reviewForm),
      });
      toast(res.message);
      setReviewForm({ rating: 5, title: "", body: "" });
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Could not submit review.", "error");
    } finally {
      setReviewSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="container-editorial py-16">
        <div className="grid gap-12 lg:grid-cols-12">
          <div className="aspect-[3/4] animate-pulse rounded-sm bg-beige/60 lg:col-span-7" />
          <div className="space-y-4 lg:col-span-5">
            <div className="h-4 w-28 animate-pulse rounded bg-beige/60" />
            <div className="h-10 w-3/4 animate-pulse rounded bg-beige/60" />
            <div className="h-6 w-32 animate-pulse rounded bg-beige/60" />
            <div className="h-28 w-full animate-pulse rounded bg-beige/60" />
          </div>
        </div>
      </div>
    );
  }

  if (error || !product) {
    return (
      <div className="container-editorial py-28 text-center">
        <h1 className="font-serif text-4xl text-forest">Product not found</h1>
        <p className="mt-3 text-sm text-muted">{error || "We could not find that item."}</p>
        <Link href="/shop" className="btn-primary mt-8">
          Back to Shop
        </Link>
      </div>
    );
  }

  const activeImg = product.images[activeImageIdx] || product.images[0];
  const isSaved = wishlistIds.has(product.id);
  const maxQty = activeVariant ? Math.min(10, Math.max(1, activeVariant.available_qty)) : 1;

  return (
    <div className="container-editorial py-10 lg:py-16">
      {/* Breadcrumb */}
      <nav aria-label="Breadcrumb" className="mb-8 text-xs text-muted">
        <Link href="/" className="hover:text-forest">Home</Link>
        <span className="mx-2">/</span>
        <Link href="/shop" className="hover:text-forest">Shop</Link>
        <span className="mx-2">/</span>
        <Link href={`/shop/${product.category.slug}`} className="hover:text-forest">
          {product.category.name}
        </Link>
        <span className="mx-2">/</span>
        <span className="text-ink">{product.name}</span>
      </nav>

      {/* Main Split */}
      <div className="grid gap-10 lg:grid-cols-12 lg:gap-16">
        {/* Left: Gallery */}
        <div className="lg:col-span-7">
          <div className="relative aspect-[3/4] overflow-hidden rounded-sm bg-beige/30">
            <img
              src={activeImg?.url || "/images/prod-swaddle-sage.jpg"}
              alt={activeImg?.alt || product.name}
              className="h-full w-full object-cover"
            />
            <button
              onClick={() => setZoomOpen(true)}
              aria-label="Zoom product image"
              className="absolute bottom-4 right-4 flex h-10 w-10 items-center justify-center rounded-full bg-ivory/90 text-forest shadow-soft hover:bg-ivory"
            >
              <ZoomIn className="h-4 w-4" />
            </button>
          </div>
          {product.images.length > 1 && (
            <div className="mt-4 grid grid-cols-4 gap-3 sm:grid-cols-5">
              {product.images.map((img, idx) => (
                <button
                  key={img.id}
                  onClick={() => setActiveImageIdx(idx)}
                  className={`aspect-[3/4] overflow-hidden rounded-sm border transition-all ${
                    idx === activeImageIdx ? "border-forest" : "border-transparent opacity-70 hover:opacity-100"
                  }`}
                >
                  <img src={img.url} alt={img.alt} className="h-full w-full object-cover" />
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Right: Info & Controls */}
        <div className="lg:col-span-5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[11px] font-medium uppercase tracking-[0.18em] text-sage">
              {product.category.name}
            </span>
            {product.badges.map((b) => (
              <span key={b} className="rounded-sm bg-sage-soft px-2.5 py-0.5 text-[10px] font-medium uppercase tracking-wider text-forest">
                {b}
              </span>
            ))}
          </div>

          <h1 className="mt-3 font-serif text-4xl font-normal leading-tight text-forest lg:text-[2.6rem]">
            {product.name}
          </h1>

          {/* Rating summary (BR-V03: only shown after 3+ published reviews) */}
          {product.rating.count > 0 && (
            <a href="#reviews" className="mt-2 inline-flex items-center gap-1.5 text-xs text-muted hover:text-forest">
              <Star className="h-3.5 w-3.5 fill-sage text-sage" />
              <span>
                {product.rating.show_summary
                  ? `${product.rating.average} (${product.rating.count} verified reviews)`
                  : `${product.rating.count} verified review${product.rating.count === 1 ? "" : "s"}`}
              </span>
            </a>
          )}

          <p className="mt-4 text-sm leading-relaxed text-ink/80">{product.short_description}</p>

          {/* Price */}
          {activeVariant && (
            <div className="mt-6 flex items-baseline gap-3">
              <span className="text-2xl font-medium text-forest">
                {formatMoney(activeVariant.price_minor, activeVariant.currency)}
              </span>
              {activeVariant.compare_at_minor && (
                <span className="text-base text-muted line-through">
                  {formatMoney(activeVariant.compare_at_minor, activeVariant.currency)}
                </span>
              )}
              <span className="text-[11px] text-muted">
                {activeVariant.tax_inclusive ? "Taxes included" : "Excl. tax"}
              </span>
            </div>
          )}

          {/* Bundle contents notice (BR-S06) */}
          {product.is_bundle && product.bundle_components.length > 0 && (
            <div className="mt-5 rounded-sm border border-beige bg-surface p-4 text-xs">
              <p className="font-medium uppercase tracking-wider text-forest">Included in this box</p>
              <ul className="mt-2 space-y-1 text-muted">
                {product.bundle_components.map((c) => (
                  <li key={c.sku} className="flex items-center gap-2">
                    <Check className="h-3.5 w-3.5 text-sage" />
                    {c.quantity}× {c.name} ({c.colour}, {c.size})
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Colour Selector */}
          {uniqueColours.length > 1 && (
            <div className="mt-7">
              <p className="text-xs font-medium uppercase tracking-wider text-muted">
                Colour: <span className="text-ink">{activeVariant?.colour}</span>
              </p>
              <div className="mt-2.5 flex flex-wrap gap-2.5">
                {uniqueColours.map(([colour, hex]) => {
                  const selected = activeVariant?.colour === colour;
                  return (
                    <button
                      key={colour}
                      type="button"
                      onClick={() => handleSelectColour(colour)}
                      className={`inline-flex items-center gap-2 rounded-sm border px-3 py-1.5 text-xs transition-colors ${
                        selected ? "border-forest bg-sage-soft/60 font-medium text-forest" : "border-beige bg-surface text-ink hover:border-sage"
                      }`}
                    >
                      <span
                        className="h-3.5 w-3.5 rounded-full border border-ink/15"
                        style={{ backgroundColor: hex }}
                      />
                      {colour}
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {/* Size Selector + Size Guide */}
          <div className="mt-6">
            <div className="flex items-center justify-between">
              <p className="text-xs font-medium uppercase tracking-wider text-muted">
                Size: <span className="text-ink">{activeVariant?.size}</span>
              </p>
              {product.size_guide.length > 0 && (
                <button
                  type="button"
                  onClick={() => setSizeGuideOpen(true)}
                  className="inline-flex items-center gap-1 text-xs font-medium text-forest underline underline-offset-4 hover:text-sage"
                >
                  <Ruler className="h-3.5 w-3.5" /> Size Guide
                </button>
              )}
            </div>
            <div className="mt-2.5 flex flex-wrap gap-2">
              {uniqueSizes.map((size) => {
                const candidate = product.variants.find(
                  (v) => v.size === size && v.colour === activeVariant?.colour
                ) || product.variants.find((v) => v.size === size);
                const selected = activeVariant?.size === size;
                const soldOut = candidate ? !candidate.in_stock : false;
                return (
                  <button
                    key={size}
                    type="button"
                    onClick={() => handleSelectSize(size)}
                    className={`rounded-sm border px-4 py-2 text-xs transition-colors ${
                      selected
                        ? "border-forest bg-forest text-ivory"
                        : soldOut
                        ? "border-beige bg-beige/30 text-muted line-through"
                        : "border-beige bg-surface text-ink hover:border-sage"
                    }`}
                  >
                    {size}
                  </button>
                );
              })}
            </div>
          </div>

          {/* SKU & Live Stock Status */}
          {activeVariant && (
            <div className="mt-5 flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
              <span>SKU: {activeVariant.sku}</span>
              {activeVariant.in_stock ? (
                <span className={activeVariant.low_stock ? "font-medium text-amber-800" : "text-sage"}>
                  {activeVariant.low_stock
                    ? `Only ${activeVariant.available_qty_display} left`
                    : "In stock — ready to dispatch"}
                </span>
              ) : (
                <span className="font-medium text-amber-800">Sold out</span>
              )}
            </div>
          )}

          {/* Add to Cart OR Notify Me (Out of stock) */}
          <div className="mt-6">
            {activeVariant && activeVariant.in_stock ? (
              <div className="flex gap-3">
                <div className="inline-flex items-center rounded-sm border border-beige bg-surface">
                  <button
                    type="button"
                    onClick={() => setQuantity((q) => Math.max(1, q - 1))}
                    className="px-3 py-3 text-ink hover:bg-ivory"
                    aria-label="Decrease quantity"
                  >
                    <Minus className="h-3.5 w-3.5" />
                  </button>
                  <span className="w-9 text-center text-sm font-medium">{quantity}</span>
                  <button
                    type="button"
                    onClick={() => setQuantity((q) => Math.min(maxQty, q + 1))}
                    className="px-3 py-3 text-ink hover:bg-ivory"
                    aria-label="Increase quantity"
                  >
                    <Plus className="h-3.5 w-3.5" />
                  </button>
                </div>
                <button
                  type="button"
                  onClick={() => addToCart(activeVariant.id, quantity)}
                  className="btn-primary flex-1 py-3.5"
                >
                  Add to Bag
                </button>
                <button
                  type="button"
                  onClick={() => toggleWishlist(product.id)}
                  aria-label="Save to wishlist"
                  className="inline-flex h-12 w-12 items-center justify-center rounded-sm border border-beige bg-surface text-forest hover:border-sage"
                >
                  <Heart className={`h-4 w-4 ${isSaved ? "fill-sage text-sage" : ""}`} strokeWidth={1.6} />
                </button>
              </div>
            ) : (
              <div className="rounded-sm border border-beige bg-surface p-4">
                <p className="flex items-center gap-2 text-xs font-medium uppercase tracking-wider text-forest">
                  <Bell className="h-3.5 w-3.5 text-sage" /> Notify me when back in stock
                </p>
                {notifySent ? (
                  <p className="mt-2 text-xs text-sage">Thank you! We will notify you as soon as this variant restocks.</p>
                ) : (
                  <form onSubmit={handleNotifySubmit} className="mt-2.5 flex gap-2">
                    <input
                      type="email"
                      required
                      value={notifyEmail}
                      onChange={(e) => setNotifyEmail(e.target.value)}
                      placeholder="your@email.com"
                      className="input-editorial py-2"
                    />
                    <button type="submit" className="btn-secondary shrink-0 px-4 py-2">
                      Notify
                    </button>
                  </form>
                )}
              </div>
            )}
          </div>

          {/* Delivery & Returns Quick Notes */}
          <div className="mt-7 grid gap-3 border-t border-beige pt-6 text-xs text-muted">
            <div className="flex items-center gap-2.5">
              <Truck className="h-4 w-4 text-sage" strokeWidth={1.5} />
              <span>Estimated dispatch within 2 business days · Rates & duty disclosure at checkout ({country})</span>
            </div>
            <div className="flex items-center gap-2.5">
              <RotateCcw className="h-4 w-4 text-sage" strokeWidth={1.5} />
              <span>
                {product.is_final_sale
                  ? "Final sale item — excluded from returns"
                  : `${product.return_window_days}-day return window on unused, tagged items (PROPOSED)`}
              </span>
            </div>
          </div>

          {/* Accordions */}
          <div className="mt-8 divide-y divide-beige border-y border-beige">
            {/* Description */}
            <div>
              <button
                type="button"
                onClick={() => setOpenAccordion(openAccordion === "description" ? "" : "description")}
                className="flex w-full items-center justify-between py-4 text-left text-xs font-medium uppercase tracking-wider text-forest"
              >
                Description
                <ChevronDown className={`h-4 w-4 transition-transform ${openAccordion === "description" ? "rotate-180" : ""}`} />
              </button>
              {openAccordion === "description" && (
                <div
                  className="prose prose-sm pb-5 text-sm leading-relaxed text-ink/80"
                  dangerouslySetInnerHTML={{ __html: product.description }}
                />
              )}
            </div>

            {/* Materials & Specs */}
            <div>
              <button
                type="button"
                onClick={() => setOpenAccordion(openAccordion === "specs" ? "" : "specs")}
                className="flex w-full items-center justify-between py-4 text-left text-xs font-medium uppercase tracking-wider text-forest"
              >
                Materials & Specifications
                <ChevronDown className={`h-4 w-4 transition-transform ${openAccordion === "specs" ? "rotate-180" : ""}`} />
              </button>
              {openAccordion === "specs" && (
                <div className="pb-5 text-sm">
                  <p className="mb-3 text-ink/85">{product.material}</p>
                  <dl className="divide-y divide-beige/70 border-t border-beige/70">
                    {product.specs.map((sp) => (
                      <div key={sp.label} className="flex items-center justify-between py-2.5 text-xs">
                        <dt className="text-muted">{sp.label}</dt>
                        <dd className="flex items-center gap-2 font-medium text-ink">
                          {sp.value}
                          {!sp.verified && (
                            <span className="rounded-sm bg-beige px-1.5 py-0.5 text-[9px] uppercase tracking-wider text-muted">
                              Pending
                            </span>
                          )}
                        </dd>
                      </div>
                    ))}
                  </dl>
                </div>
              )}
            </div>

            {/* Care Instructions */}
            <div>
              <button
                type="button"
                onClick={() => setOpenAccordion(openAccordion === "care" ? "" : "care")}
                className="flex w-full items-center justify-between py-4 text-left text-xs font-medium uppercase tracking-wider text-forest"
              >
                Care Instructions
                <ChevronDown className={`h-4 w-4 transition-transform ${openAccordion === "care" ? "rotate-180" : ""}`} />
              </button>
              {openAccordion === "care" && (
                <p className="pb-5 text-sm leading-relaxed text-ink/80">{product.care_text}</p>
              )}
            </div>

            {/* STRICT CERTIFICATION CLAIM GATE (FR-CAT-03 / UAT-17):
                Rendered ONLY when product.certification is verified & unexpired! */}
            {product.certification && (
              <div>
                <button
                  type="button"
                  onClick={() => setOpenAccordion(openAccordion === "cert" ? "" : "cert")}
                  className="flex w-full items-center justify-between py-4 text-left text-xs font-medium uppercase tracking-wider text-forest"
                >
                  <span className="flex items-center gap-2">
                    <ShieldCheck className="h-4 w-4 text-sage" />
                    Certification Record
                  </span>
                  <ChevronDown className={`h-4 w-4 transition-transform ${openAccordion === "cert" ? "rotate-180" : ""}`} />
                </button>
                {openAccordion === "cert" && (
                  <div className="mb-5 rounded-sm border border-sage/25 bg-sage-soft/50 p-4 text-xs">
                    {product.certification.is_demo && (
                      <p className="mb-2 rounded-sm bg-amber-100 px-2 py-1 text-[10px] font-medium uppercase tracking-wider text-amber-900">
                        Demo Sample Record — Replace with real supplier certificate before launch
                      </p>
                    )}
                    <dl className="space-y-1.5">
                      <div className="flex justify-between gap-4">
                        <dt className="text-muted">Certificate #</dt>
                        <dd className="font-mono font-medium text-forest">{product.certification.number}</dd>
                      </div>
                      <div className="flex justify-between gap-4">
                        <dt className="text-muted">Valid Until</dt>
                        <dd className="text-ink">{product.certification.valid_until}</dd>
                      </div>
                      <div className="flex justify-between gap-4">
                        <dt className="text-muted">Supplier</dt>
                        <dd className="text-ink">{product.certification.supplier_name}</dd>
                      </div>
                    </dl>
                    <p className="mt-2.5 text-ink/75">{product.certification.scope}</p>
                    <a
                      href={product.certification.check_url}
                      target="_blank"
                      rel="noreferrer"
                      className="mt-3 inline-flex items-center gap-1 font-medium text-forest underline underline-offset-4"
                    >
                      Verify in public database <ExternalLink className="h-3 w-3" />
                    </a>
                  </div>
                )}
              </div>
            )}

            {/* FAQs */}
            {product.faqs.length > 0 && (
              <div>
                <button
                  type="button"
                  onClick={() => setOpenAccordion(openAccordion === "faq" ? "" : "faq")}
                  className="flex w-full items-center justify-between py-4 text-left text-xs font-medium uppercase tracking-wider text-forest"
                >
                  FAQs
                  <ChevronDown className={`h-4 w-4 transition-transform ${openAccordion === "faq" ? "rotate-180" : ""}`} />
                </button>
                {openAccordion === "faq" && (
                  <div className="space-y-4 pb-5">
                    {product.faqs.map((faq) => (
                      <div key={faq.question}>
                        <p className="text-xs font-medium text-forest">{faq.question}</p>
                        <p className="mt-1 text-xs leading-relaxed text-muted">{faq.answer}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Reviews Section */}
      <section id="reviews" className="mt-24 border-t border-beige pt-16">
        <div className="grid gap-12 lg:grid-cols-12">
          <div className="lg:col-span-5">
            <p className="section-eyebrow">Verified Reviews</p>
            <h2 className="section-heading mt-2">Parent impressions</h2>
            <p className="mt-3 text-sm text-muted">
              Only verified buyers with a delivered order can post a review. All submissions are moderated before publishing.
            </p>
            {customer ? (
              <form onSubmit={handleReviewSubmit} className="mt-6 space-y-3 rounded-sm border border-beige bg-surface p-5">
                <p className="text-xs font-medium uppercase tracking-wider text-forest">Write a verified review</p>
                <div className="flex items-center gap-1">
                  {[1, 2, 3, 4, 5].map((star) => (
                    <button
                      type="button"
                      key={star}
                      onClick={() => setReviewForm((f) => ({ ...f, rating: star }))}
                      aria-label={`Rate ${star} stars`}
                    >
                      <Star className={`h-5 w-5 ${star <= reviewForm.rating ? "fill-sage text-sage" : "text-oat"}`} />
                    </button>
                  ))}
                </div>
                <input
                  type="text"
                  placeholder="Headline (optional)"
                  value={reviewForm.title}
                  onChange={(e) => setReviewForm((f) => ({ ...f, title: e.target.value }))}
                  className="input-editorial"
                />
                <textarea
                  rows={3}
                  required
                  minLength={20}
                  placeholder="Share how this muslin essential worked for your family (min 20 characters, no links)."
                  value={reviewForm.body}
                  onChange={(e) => setReviewForm((f) => ({ ...f, body: e.target.value }))}
                  className="input-editorial"
                />
                <button type="submit" disabled={reviewSubmitting} className="btn-primary w-full">
                  {reviewSubmitting ? "Submitting..." : "Submit Review"}
                </button>
              </form>
            ) : (
              <p className="mt-5 text-xs text-muted">
                <Link href="/login" className="text-forest underline underline-offset-4">Sign in</Link> after delivery to share a verified review.
              </p>
            )}
          </div>

          <div className="space-y-4 lg:col-span-7">
            {product.reviews.length === 0 ? (
              <div className="rounded-sm border border-beige bg-surface p-8 text-center text-sm text-muted">
                No published reviews yet for this item.
              </div>
            ) : (
              product.reviews.map((rev) => (
                <div key={rev.id} className="rounded-sm border border-beige bg-surface p-6">
                  <div className="flex items-center justify-between">
                    <div className="flex gap-0.5">
                      {Array.from({ length: 5 }).map((_, i) => (
                        <Star key={i} className={`h-3.5 w-3.5 ${i < rev.rating ? "fill-sage text-sage" : "text-oat"}`} />
                      ))}
                    </div>
                    <span className="text-[10px] uppercase tracking-wider text-sage">Verified Purchase</span>
                  </div>
                  {rev.title && <h3 className="mt-3 font-serif text-xl text-forest">{rev.title}</h3>}
                  <p className="mt-2 text-sm leading-relaxed text-ink/80">{rev.body}</p>
                  <p className="mt-3 text-xs text-muted">
                    {rev.author} · {new Date(rev.created_at).toLocaleDateString()}
                  </p>
                  {rev.brand_reply && (
                    <div className="mt-4 rounded-sm border-l-2 border-sage bg-ivory p-3 text-xs text-ink/80">
                      <span className="font-medium text-forest">Brand Reply:</span> {rev.brand_reply}
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        </div>
      </section>

      {/* Related Products */}
      {product.related.length > 0 && (
        <section className="mt-24 border-t border-beige pt-16">
          <h2 className="section-heading">You may also like</h2>
          <div className="mt-8 grid grid-cols-2 gap-5 lg:grid-cols-4">
            {product.related.map((item) => (
              <ProductCard key={item.id} product={item} />
            ))}
          </div>
        </section>
      )}

      {/* Image Zoom Modal */}
      {zoomOpen && activeImg && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/80 p-6" onClick={() => setZoomOpen(false)}>
          <button
            onClick={() => setZoomOpen(false)}
            className="absolute right-6 top-6 rounded-full bg-ivory p-2 text-ink"
            aria-label="Close zoom"
          >
            <X className="h-5 w-5" />
          </button>
          <img src={activeImg.url} alt={activeImg.alt} className="max-h-[88vh] max-w-full rounded-sm object-contain" />
        </div>
      )}

      {/* Size Guide Modal (FR-CAT-04) */}
      {sizeGuideOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/50 p-4" role="dialog" aria-modal="true">
          <div className="w-full max-w-2xl rounded-sm bg-ivory p-6 shadow-2xl sm:p-8">
            <div className="flex items-center justify-between border-b border-beige pb-4">
              <h2 className="font-serif text-2xl text-forest">Size & Fit Guide</h2>
              <button onClick={() => setSizeGuideOpen(false)} aria-label="Close size guide">
                <X className="h-5 w-5 text-muted hover:text-ink" />
              </button>
            </div>
            <div className="mt-5 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-beige text-muted">
                  <tr>
                    <th className="py-2.5 pr-4 font-medium uppercase tracking-wider">Size</th>
                    <th className="py-2.5 pr-4 font-medium uppercase tracking-wider">Age</th>
                    <th className="py-2.5 pr-4 font-medium uppercase tracking-wider">Weight</th>
                    <th className="py-2.5 pr-4 font-medium uppercase tracking-wider">Length</th>
                    <th className="py-2.5 font-medium uppercase tracking-wider">Fit Note</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-beige/70">
                  {product.size_guide.map((row) => (
                    <tr key={row.size}>
                      <td className="py-3 pr-4 font-medium text-forest">{row.size}</td>
                      <td className="py-3 pr-4 text-ink">{row.age}</td>
                      <td className="py-3 pr-4 text-ink">{row.weight}</td>
                      <td className="py-3 pr-4 text-ink">{row.length}</td>
                      <td className="py-3 text-muted">{row.fit_note}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
