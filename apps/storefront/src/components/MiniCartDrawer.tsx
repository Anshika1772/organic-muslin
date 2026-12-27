"use client";

import React from "react";
import Link from "next/link";
import { X, Plus, Minus, Trash2, ShoppingBag, ArrowRight } from "lucide-react";
import { useStore } from "@/components/StoreProvider";
import { formatMoney } from "@/lib/money";

export function MiniCartDrawer() {
  const { cart, cartOpen, setCartOpen, updateCartQty, removeCartItem, cartLoading } = useStore();

  if (!cartOpen) return null;

  const threshold = cart?.free_shipping_threshold_minor || 0;
  const remaining = Math.max(0, threshold - (cart?.estimated_total_minor || 0));
  const progress = threshold > 0 ? Math.min(100, ((cart?.estimated_total_minor || 0) / threshold) * 100) : 100;

  return (
    <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-label="Shopping bag">
      <div className="fixed inset-0 bg-ink/35 backdrop-blur-[2px]" onClick={() => setCartOpen(false)} />
      <div className="relative z-10 flex h-full w-full max-w-md flex-col bg-ivory shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-beige px-6 py-4">
          <div className="flex items-center gap-2">
            <ShoppingBag className="h-4 w-4 text-forest" strokeWidth={1.6} />
            <h2 className="font-serif text-xl text-forest">Your Bag ({cart?.item_count || 0})</h2>
          </div>
          <button
            onClick={() => setCartOpen(false)}
            className="rounded-sm p-1 text-muted hover:text-ink"
            aria-label="Close bag"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Free shipping indicator */}
        {cart && cart.items.length > 0 && threshold > 0 && (
          <div className="border-b border-beige bg-sage-soft/50 px-6 py-3">
            <p className="mb-1.5 text-xs text-forest">
              {remaining > 0
                ? `Add ${formatMoney(remaining, cart.currency)} more for complimentary standard shipping.`
                : "You've unlocked complimentary standard shipping."}
            </p>
            <div className="h-1 w-full overflow-hidden rounded-full bg-beige">
              <div className="h-full bg-sage transition-all duration-300" style={{ width: `${progress}%` }} />
            </div>
          </div>
        )}

        {/* Items */}
        <div className="flex-1 overflow-y-auto px-6 py-5">
          {!cart || cart.items.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center text-center">
              <ShoppingBag className="mb-4 h-10 w-10 text-oat" strokeWidth={1.2} />
              <p className="font-serif text-2xl text-forest">Your bag is empty</p>
              <p className="mt-2 max-w-xs text-sm text-muted">
                Explore calm, breathable organic muslin essentials for newborns and gifting.
              </p>
              <Link href="/shop" onClick={() => setCartOpen(false)} className="btn-primary mt-6">
                Browse Essentials
              </Link>
            </div>
          ) : (
            <div className="divide-y divide-beige">
              {cart.warnings.length > 0 && (
                <div className="mb-4 rounded-sm border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                  {cart.warnings.map((w, idx) => (
                    <p key={idx}>{w}</p>
                  ))}
                </div>
              )}
              {cart.items.map((item) => (
                <div key={item.variant_id} className="flex gap-4 py-4">
                  <Link
                    href={`/product/${item.slug}`}
                    onClick={() => setCartOpen(false)}
                    className="h-24 w-20 shrink-0 overflow-hidden rounded-sm bg-beige/40"
                  >
                    <img src={item.image} alt={item.image_alt} className="h-full w-full object-cover" />
                  </Link>
                  <div className="flex flex-1 flex-col justify-between">
                    <div>
                      <div className="flex items-start justify-between gap-2">
                        <Link
                          href={`/product/${item.slug}`}
                          onClick={() => setCartOpen(false)}
                          className="text-sm font-medium text-ink hover:text-forest"
                        >
                          {item.name}
                        </Link>
                        <button
                          onClick={() => removeCartItem(item.variant_id)}
                          disabled={cartLoading}
                          className="text-muted hover:text-ink"
                          aria-label={`Remove ${item.name}`}
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                      <p className="mt-0.5 text-xs text-muted">
                        {item.colour} · {item.size}
                      </p>
                      {!item.available && (
                        <p className="mt-1 text-xs font-medium text-amber-800">Sold out — remove to continue</p>
                      )}
                    </div>
                    <div className="mt-3 flex items-center justify-between">
                      <div className="inline-flex items-center rounded-sm border border-beige bg-surface">
                        <button
                          onClick={() => updateCartQty(item.variant_id, item.quantity - 1)}
                          disabled={cartLoading}
                          className="px-2 py-1 text-ink hover:bg-ivory disabled:opacity-40"
                          aria-label="Decrease quantity"
                        >
                          <Minus className="h-3 w-3" />
                        </button>
                        <span className="w-7 text-center text-xs font-medium">{item.quantity}</span>
                        <button
                          onClick={() => updateCartQty(item.variant_id, item.quantity + 1)}
                          disabled={cartLoading || item.quantity >= Math.min(10, item.available_qty)}
                          className="px-2 py-1 text-ink hover:bg-ivory disabled:opacity-40"
                          aria-label="Increase quantity"
                        >
                          <Plus className="h-3 w-3" />
                        </button>
                      </div>
                      <span className="text-sm font-medium text-forest">
                        {formatMoney(item.line_total_minor, cart.currency)}
                      </span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Footer CTA */}
        {cart && cart.items.length > 0 && (
          <div className="border-t border-beige bg-surface px-6 py-5">
            <div className="flex items-center justify-between text-sm">
              <span className="text-muted">Subtotal</span>
              <span className="font-medium text-ink">{formatMoney(cart.subtotal_minor, cart.currency)}</span>
            </div>
            {cart.discount_minor > 0 && (
              <div className="mt-1 flex items-center justify-between text-xs text-sage">
                <span>Discount ({cart.coupon?.code})</span>
                <span>−{formatMoney(cart.discount_minor, cart.currency)}</span>
              </div>
            )}
            <p className="mt-1.5 text-[11px] text-muted">
              Shipping, taxes, and any duties are calculated accurately at checkout.
            </p>
            <div className="mt-4 flex flex-col gap-2">
              <Link href="/checkout" onClick={() => setCartOpen(false)} className="btn-primary w-full">
                Proceed to Checkout <ArrowRight className="h-3.5 w-3.5" />
              </Link>
              <Link href="/cart" onClick={() => setCartOpen(false)} className="btn-secondary w-full">
                View Full Bag
              </Link>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
