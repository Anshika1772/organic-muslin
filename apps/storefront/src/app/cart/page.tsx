"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Minus, Plus, Trash2, ArrowRight, Tag, ShoppingBag } from "lucide-react";
import { useStore } from "@/components/StoreProvider";
import { formatMoney } from "@/lib/money";

export default function CartPage() {
  const { cart, cartLoading, updateCartQty, removeCartItem, applyCoupon, removeCoupon } = useStore();
  const [couponCode, setCouponCode] = useState("");
  const [couponError, setCouponError] = useState("");

  const handleApplyCoupon = async (e: React.FormEvent) => {
    e.preventDefault();
    setCouponError("");
    const res = await applyCoupon(couponCode.trim());
    if (!res.ok) setCouponError(res.error || "This code is invalid or has expired.");
    else setCouponCode("");
  };

  if (!cart || cart.items.length === 0) {
    return (
      <div className="container-editorial py-24 text-center">
        <ShoppingBag className="mx-auto mb-5 h-12 w-12 text-oat" strokeWidth={1.2} />
        <h1 className="font-serif text-4xl font-normal text-forest">Your shopping bag is empty</h1>
        <p className="mx-auto mt-3 max-w-md text-sm text-muted">
          Thoughtfully woven organic muslin swaddles, rompers, and gift boxes are waiting to be explored.
        </p>
        <Link href="/shop" className="btn-primary mt-8">
          Continue Shopping
        </Link>
      </div>
    );
  }

  return (
    <div className="container-editorial py-12 lg:py-16">
      <h1 className="font-serif text-4xl font-normal text-forest">Shopping Bag</h1>
      <p className="mt-2 text-sm text-muted">
        All totals and stock availability are verified directly on our server.
      </p>

      {cart.warnings.length > 0 && (
        <div className="mt-6 rounded-sm border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
          {cart.warnings.map((w, i) => (
            <p key={i}>{w}</p>
          ))}
        </div>
      )}

      <div className="mt-10 grid gap-12 lg:grid-cols-12">
        {/* Line Items */}
        <div className="lg:col-span-8">
          <div className="divide-y divide-beige border-y border-beige">
            {cart.items.map((item) => (
              <div key={item.variant_id} className="flex gap-5 py-6">
                <Link href={`/product/${item.slug}`} className="h-28 w-24 shrink-0 overflow-hidden rounded-sm bg-beige/40">
                  <img src={item.image} alt={item.image_alt} className="h-full w-full object-cover" />
                </Link>
                <div className="flex flex-1 flex-col justify-between sm:flex-row sm:items-center sm:gap-6">
                  <div>
                    <Link href={`/product/${item.slug}`} className="font-serif text-xl text-forest hover:text-sage">
                      {item.name}
                    </Link>
                    <p className="mt-1 text-xs text-muted">
                      {item.colour} · {item.size} · SKU {item.sku}
                    </p>
                    <p className="mt-1.5 text-sm text-ink">{formatMoney(item.unit_price_minor, cart.currency)} each</p>
                  </div>

                  <div className="mt-4 flex items-center justify-between gap-6 sm:mt-0">
                    <div className="inline-flex items-center rounded-sm border border-beige bg-surface">
                      <button
                        onClick={() => updateCartQty(item.variant_id, item.quantity - 1)}
                        disabled={cartLoading}
                        className="px-2.5 py-1.5 text-ink hover:bg-ivory"
                        aria-label="Decrease quantity"
                      >
                        <Minus className="h-3.5 w-3.5" />
                      </button>
                      <span className="w-8 text-center text-sm font-medium">{item.quantity}</span>
                      <button
                        onClick={() => updateCartQty(item.variant_id, item.quantity + 1)}
                        disabled={cartLoading || item.quantity >= Math.min(10, item.available_qty)}
                        className="px-2.5 py-1.5 text-ink hover:bg-ivory disabled:opacity-40"
                        aria-label="Increase quantity"
                      >
                        <Plus className="h-3.5 w-3.5" />
                      </button>
                    </div>

                    <div className="text-right">
                      <p className="text-sm font-medium text-forest">
                        {formatMoney(item.line_total_minor, cart.currency)}
                      </p>
                      <button
                        onClick={() => removeCartItem(item.variant_id)}
                        className="mt-1 inline-flex items-center gap-1 text-[11px] text-muted hover:text-ink"
                      >
                        <Trash2 className="h-3 w-3" /> Remove
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>

          <Link href="/shop" className="btn-ghost mt-6">
            ← Continue Shopping
          </Link>
        </div>

        {/* Summary */}
        <aside className="lg:col-span-4">
          <div className="rounded-sm border border-beige bg-surface p-6">
            <h2 className="font-serif text-2xl text-forest">Order Summary</h2>

            {/* Coupon Form */}
            <form onSubmit={handleApplyCoupon} className="mt-5">
              <label className="label-editorial">Promo Code</label>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={couponCode}
                  onChange={(e) => setCouponCode(e.target.value)}
                  placeholder="Try WELCOME10"
                  className="input-editorial py-2"
                />
                <button type="submit" className="btn-secondary shrink-0 px-4 py-2">
                  Apply
                </button>
              </div>
              {couponError && <p className="mt-1.5 text-xs text-amber-800">{couponError}</p>}
              {cart.coupon && (
                <div className="mt-2.5 flex items-center justify-between rounded-sm bg-sage-soft px-3 py-1.5 text-xs text-forest">
                  <span className="flex items-center gap-1.5 font-medium">
                    <Tag className="h-3.5 w-3.5" /> {cart.coupon.code}
                  </span>
                  <button type="button" onClick={removeCoupon} className="underline">
                    Remove
                  </button>
                </div>
              )}
            </form>

            <dl className="mt-6 space-y-2.5 border-t border-beige pt-5 text-sm">
              <div className="flex justify-between">
                <dt className="text-muted">Subtotal</dt>
                <dd className="text-ink">{formatMoney(cart.subtotal_minor, cart.currency)}</dd>
              </div>
              {cart.discount_minor > 0 && (
                <div className="flex justify-between text-sage">
                  <dt>Discount</dt>
                  <dd>−{formatMoney(cart.discount_minor, cart.currency)}</dd>
                </div>
              )}
              <div className="flex justify-between text-xs text-muted">
                <dt>Shipping & duties</dt>
                <dd>Calculated at checkout</dd>
              </div>
              <div className="flex justify-between border-t border-beige pt-3 text-base font-medium text-forest">
                <dt>Estimated Total</dt>
                <dd>{formatMoney(cart.estimated_total_minor, cart.currency)}</dd>
              </div>
            </dl>

            <Link href="/checkout" className="btn-primary mt-6 w-full py-3.5">
              Proceed to Checkout <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </aside>
      </div>
    </div>
  );
}
