"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiFetch, ApiError, setStoredCustomerToken } from "@/lib/api";
import type { CartState, CustomerProfile, StoreConfig } from "@/lib/types";
import { CheckCircle2, AlertCircle, X } from "lucide-react";

interface ToastMsg {
  id: number;
  type: "success" | "error" | "info";
  message: string;
}

interface StoreContextValue {
  config: StoreConfig | null;
  country: string;
  setCountry: (code: string) => void;
  cart: CartState | null;
  cartLoading: boolean;
  cartOpen: boolean;
  setCartOpen: (open: boolean) => void;
  refreshCart: (countryOverride?: string) => Promise<void>;
  addToCart: (variantId: string, quantity?: number) => Promise<boolean>;
  updateCartQty: (variantId: string, quantity: number) => Promise<void>;
  removeCartItem: (variantId: string) => Promise<void>;
  applyCoupon: (code: string) => Promise<{ ok: boolean; error?: string }>;
  removeCoupon: () => Promise<void>;
  customer: CustomerProfile | null;
  setCustomer: (c: CustomerProfile | null) => void;
  refreshCustomer: () => Promise<void>;
  logout: () => Promise<void>;
  wishlistIds: Set<string>;
  toggleWishlist: (productId: string) => Promise<void>;
  toast: (message: string, type?: "success" | "error" | "info") => void;
}

const StoreContext = createContext<StoreContextValue | null>(null);

export function StoreProvider({ children }: { children: React.ReactNode }) {
  const [config, setConfig] = useState<StoreConfig | null>(null);
  const [country, setCountryState] = useState<string>("IN");
  const [cart, setCart] = useState<CartState | null>(null);
  const [cartLoading, setCartLoading] = useState(false);
  const [cartOpen, setCartOpen] = useState(false);
  const [customer, setCustomer] = useState<CustomerProfile | null>(null);
  const [wishlistIds, setWishlistIds] = useState<Set<string>>(new Set());
  const [toasts, setToasts] = useState<ToastMsg[]>([]);

  const toast = useCallback((message: string, type: "success" | "error" | "info" = "success") => {
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setToasts((prev) => [...prev, { id, type, message }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3800);
  }, []);

  const refreshCart = useCallback(async (countryOverride?: string) => {
    try {
      const cc = countryOverride || (typeof window !== "undefined" ? window.localStorage.getItem("omd_country") || "IN" : "IN");
      const data = await apiFetch<CartState>(`/cart/?country=${cc}`, { country: cc });
      setCart(data);
    } catch {
      // silent fallback when API temporarily unreachable
    }
  }, []);

  const refreshWishlist = useCallback(async () => {
    try {
      const res = await apiFetch<{ items: { id: string }[] }>("/me/wishlist/");
      setWishlistIds(new Set(res.items.map((i) => i.id)));
    } catch {
      setWishlistIds(new Set());
    }
  }, []);

  const refreshCustomer = useCallback(async () => {
    try {
      const data = await apiFetch<CustomerProfile>("/me/");
      setCustomer(data);
      await refreshWishlist();
    } catch {
      setCustomer(null);
      setWishlistIds(new Set());
    }
  }, [refreshWishlist]);

  useEffect(() => {
    const saved = typeof window !== "undefined" ? window.localStorage.getItem("omd_country") : null;
    const initCountry = saved || "IN";
    setCountryState(initCountry);

    apiFetch<StoreConfig>("/config/")
      .then(setConfig)
      .catch(() => null);
    refreshCart(initCountry);
    refreshCustomer();
  }, [refreshCart, refreshCustomer]);

  const setCountry = useCallback(
    (code: string) => {
      setCountryState(code);
      if (typeof window !== "undefined") window.localStorage.setItem("omd_country", code);
      refreshCart(code);
      toast(`Store market updated to ${code}`, "info");
    },
    [refreshCart, toast]
  );

  const addToCart = useCallback(
    async (variantId: string, quantity = 1) => {
      setCartLoading(true);
      try {
        const existing = cart?.items.find((i) => i.variant_id === variantId);
        const targetQty = existing ? Math.min(10, existing.quantity + quantity) : quantity;
        const data = await apiFetch<CartState>("/cart/items/", {
          method: "POST",
          body: JSON.stringify({ variant_id: variantId, quantity: targetQty, country }),
        });
        setCart(data);
        setCartOpen(true);
        toast("Added to your bag");
        return true;
      } catch (e) {
        toast(e instanceof ApiError ? e.message : "Could not add item to bag", "error");
        return false;
      } finally {
        setCartLoading(false);
      }
    },
    [cart, country, toast]
  );

  const updateCartQty = useCallback(
    async (variantId: string, quantity: number) => {
      setCartLoading(true);
      try {
        const data = await apiFetch<CartState>("/cart/items/", {
          method: "PATCH",
          body: JSON.stringify({ variant_id: variantId, quantity, country }),
        });
        setCart(data);
      } catch (e) {
        toast(e instanceof ApiError ? e.message : "Could not update quantity", "error");
      } finally {
        setCartLoading(false);
      }
    },
    [country, toast]
  );

  const removeCartItem = useCallback(
    async (variantId: string) => {
      setCartLoading(true);
      try {
        const data = await apiFetch<CartState>(`/cart/items/${variantId}/`, { method: "DELETE" });
        setCart(data);
        toast("Removed from bag", "info");
      } catch (e) {
        toast(e instanceof ApiError ? e.message : "Could not remove item", "error");
      } finally {
        setCartLoading(false);
      }
    },
    [toast]
  );

  const applyCoupon = useCallback(
    async (code: string) => {
      try {
        const data = await apiFetch<CartState>("/cart/coupon/", {
          method: "POST",
          body: JSON.stringify({ code }),
        });
        setCart(data);
        toast(`Coupon ${code.toUpperCase()} applied`);
        return { ok: true };
      } catch (e) {
        const msg = e instanceof ApiError ? e.message : "This code is invalid or has expired.";
        return { ok: false, error: msg };
      }
    },
    [toast]
  );

  const removeCoupon = useCallback(async () => {
    const data = await apiFetch<CartState>("/cart/coupon/", { method: "DELETE" });
    setCart(data);
    toast("Coupon removed", "info");
  }, [toast]);

  const logout = useCallback(async () => {
    try {
      await apiFetch("/auth/logout/", { method: "POST" });
    } catch {
      // ignore
    }
    setStoredCustomerToken(null);
    setCustomer(null);
    setWishlistIds(new Set());
    toast("Signed out", "info");
    refreshCart();
  }, [refreshCart, toast]);

  const toggleWishlist = useCallback(
    async (productId: string) => {
      if (!customer) {
        toast("Please sign in to save items to your wishlist", "info");
        return;
      }
      try {
        if (wishlistIds.has(productId)) {
          await apiFetch(`/me/wishlist/${productId}/`, { method: "DELETE" });
          setWishlistIds((prev) => {
            const next = new Set(prev);
            next.delete(productId);
            return next;
          });
          toast("Removed from wishlist", "info");
        } else {
          await apiFetch("/me/wishlist/", {
            method: "POST",
            body: JSON.stringify({ product_id: productId }),
          });
          setWishlistIds((prev) => new Set(prev).add(productId));
          toast("Saved to wishlist");
        }
      } catch (e) {
        toast(e instanceof ApiError ? e.message : "Could not update wishlist", "error");
      }
    },
    [customer, wishlistIds, toast]
  );

  return (
    <StoreContext.Provider
      value={{
        config,
        country,
        setCountry,
        cart,
        cartLoading,
        cartOpen,
        setCartOpen,
        refreshCart,
        addToCart,
        updateCartQty,
        removeCartItem,
        applyCoupon,
        removeCoupon,
        customer,
        setCustomer,
        refreshCustomer,
        logout,
        wishlistIds,
        toggleWishlist,
        toast,
      }}
    >
      {children}
      {/* Subtle Editorial Toast Stack */}
      <div className="pointer-events-none fixed bottom-5 right-5 z-[100] flex flex-col gap-2.5" aria-live="polite">
        {toasts.map((t) => (
          <div
            key={t.id}
            className="pointer-events-auto flex items-center gap-3 rounded-sm border border-beige bg-surface px-4 py-3 text-sm text-ink shadow-soft"
          >
            {t.type === "error" ? (
              <AlertCircle className="h-4 w-4 shrink-0 text-amber-800" />
            ) : (
              <CheckCircle2 className="h-4 w-4 shrink-0 text-sage" />
            )}
            <span>{t.message}</span>
            <button
              onClick={() => setToasts((prev) => prev.filter((x) => x.id !== t.id))}
              className="ml-1 text-muted hover:text-ink"
              aria-label="Dismiss notification"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        ))}
      </div>
    </StoreContext.Provider>
  );
}

export function useStore() {
  const ctx = useContext(StoreContext);
  if (!ctx) throw new Error("useStore must be used inside StoreProvider");
  return ctx;
}
