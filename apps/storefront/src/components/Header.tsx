"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Search,
  User,
  Heart,
  ShoppingBag,
  Menu,
  X,
  Globe,
  ChevronRight,
} from "lucide-react";
import { useStore } from "@/components/StoreProvider";
import { apiFetch } from "@/lib/api";
import { formatMoney } from "@/lib/money";
import type { ProductCardData } from "@/lib/types";

const NAV_LINKS = [
  { href: "/shop", label: "Shop All" },
  { href: "/shop/swaddles", label: "Swaddles" },
  { href: "/shop/baby-apparel", label: "Baby Apparel" },
  { href: "/shop/accessories", label: "Accessories" },
  { href: "/shop/gift-sets", label: "Gift Sets" },
  { href: "/materials", label: "Materials" },
];

export function Header() {
  const router = useRouter();
  const { config, country, setCountry, cart, setCartOpen, customer, wishlistIds } = useStore();
  const [bannerDismissed, setBannerDismissed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [suggestions, setSuggestions] = useState<{ products: ProductCardData[]; categories: { name: string; slug: string }[] }>({
    products: [],
    categories: [],
  });
  const searchInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (searchOpen) setTimeout(() => searchInputRef.current?.focus(), 60);
  }, [searchOpen]);

  useEffect(() => {
    if (query.trim().length < 2) {
      setSuggestions({ products: [], categories: [] });
      return;
    }
    const timer = setTimeout(async () => {
      try {
        const res = await apiFetch<{ products: ProductCardData[]; categories: { name: string; slug: string }[] }>(
          `/search/?q=${encodeURIComponent(query.trim())}&country=${country}`
        );
        setSuggestions(res);
      } catch {
        setSuggestions({ products: [], categories: [] });
      }
    }, 180);
    return () => clearTimeout(timer);
  }, [query, country]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = query.trim();
    if (!trimmed) return;
    setSearchOpen(false);
    router.push(`/search?q=${encodeURIComponent(trimmed)}`);
  };

  const brandName = config?.brand_name || process.env.NEXT_PUBLIC_BRAND_NAME || "Mridu Sut";
  const rawActiveCountries = config?.countries?.filter((c) => c.active) || [];
  const activeCountries =
    rawActiveCountries.length > 0
      ? rawActiveCountries
      : [
          { code: "IN", name: "India", currency: "INR" },
          { code: "US", name: "United States", currency: "USD" },
          { code: "GB", name: "United Kingdom", currency: "GBP" },
        ];
  const selectedCountry = activeCountries.some((c) => c.code === country)
    ? country
    : activeCountries[0].code;

  return (
    <header className="sticky top-0 z-40 border-b border-beige bg-ivory/95 backdrop-blur-md">
      {/* Announcement Bar */}
      {!bannerDismissed && (
        <div className="bg-forest px-4 py-2 text-center text-[11px] tracking-wide text-ivory">
          <div className="container-editorial relative flex items-center justify-center">
            <Link href={config?.announcement?.link || "/shop"} className="hover:underline">
              {config?.announcement?.text && !/proposed|sandbox/i.test(config.announcement.text)
                ? config.announcement.text
                : "Mridu Sut · Little Moments, Wrapped in Love. · Breathable organic muslin essentials"}
            </Link>
            <button
              onClick={() => setBannerDismissed(true)}
              className="absolute right-0 text-ivory/70 transition-colors hover:text-ivory"
              aria-label="Dismiss announcement"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      )}

      {/* Main Navigation Row */}
      <div className="container-editorial flex h-16 items-center justify-between gap-2 px-3 sm:px-8 lg:h-20 lg:gap-4 lg:px-10">
        {/* Mobile Menu Trigger + Brand Logo */}
        <div className="flex min-w-0 items-center gap-1.5 sm:gap-3">
          <button
            onClick={() => setMobileOpen(true)}
            className="shrink-0 p-1.5 text-ink lg:hidden"
            aria-label="Open menu"
          >
            <Menu className="h-5 w-5" />
          </button>
          <Link href="/" className="group flex min-w-0 items-center gap-1.5 whitespace-nowrap sm:gap-2.5">
            <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-forest font-serif text-sm italic font-medium text-ivory shadow-sm transition-transform duration-300 group-hover:rotate-12 sm:h-8 sm:w-8 sm:text-base">
              M
            </span>
            <span className="truncate font-serif text-lg font-medium tracking-[-0.015em] text-forest sm:text-2xl">
              {brandName}
            </span>
          </Link>
        </div>

        {/* Desktop Nav */}
        <nav aria-label="Primary navigation" className="hidden items-center gap-7 lg:flex">
          {NAV_LINKS.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              className="group relative py-1 font-mono text-[10px] font-medium uppercase tracking-[0.16em] text-ink/80 transition-colors hover:text-forest"
            >
              {link.label}
              <span className="absolute bottom-0 left-0 h-px w-0 bg-forest transition-all duration-300 group-hover:w-full" />
            </Link>
          ))}
        </nav>

        {/* Actions */}
        <div className="flex shrink-0 items-center gap-0.5 sm:gap-3.5">
          {/* Country Switcher */}
          <label className="hidden items-center gap-1 rounded-sm border border-beige px-2 py-1 text-[11px] font-medium text-muted sm:flex">
            <Globe className="h-3 w-3 text-sage" />
            <select
              aria-label="Select shipping country"
              value={selectedCountry}
              onChange={(e) => setCountry(e.target.value)}
              className="bg-transparent text-ink focus:outline-none"
            >
              {activeCountries.map((c) => (
                <option key={c.code} value={c.code}>
                  {c.code} · {c.currency}
                </option>
              ))}
            </select>
          </label>

          <button
            onClick={() => setSearchOpen((o) => !o)}
            className="p-1.5 text-ink/80 transition-colors hover:text-forest sm:p-2"
            aria-label="Search products"
          >
            <Search className="h-[18px] w-[18px] sm:h-[19px] sm:w-[19px]" strokeWidth={1.6} />
          </button>

          <Link
            href={customer ? "/account" : "/login"}
            className="p-1.5 text-ink/80 transition-colors hover:text-forest sm:p-2"
            aria-label={customer ? "Account dashboard" : "Sign in"}
          >
            <User className="h-[18px] w-[18px] sm:h-[19px] sm:w-[19px]" strokeWidth={1.6} />
          </Link>

          <Link
            href={customer ? "/account?tab=wishlist" : "/login"}
            className="relative hidden p-2 text-ink/80 transition-colors hover:text-forest sm:inline-flex"
            aria-label="Wishlist"
          >
            <Heart className="h-[19px] w-[19px]" strokeWidth={1.6} />
            {wishlistIds.size > 0 && (
              <span className="absolute right-0.5 top-0.5 flex h-4 w-4 items-center justify-center rounded-full bg-sage text-[10px] font-medium text-ivory">
                {wishlistIds.size}
              </span>
            )}
          </Link>

          <button
            onClick={() => setCartOpen(true)}
            className="relative flex items-center gap-1 p-1.5 text-ink/80 transition-colors hover:text-forest sm:gap-1.5 sm:p-2"
            aria-label={`Shopping bag with ${cart?.item_count || 0} items`}
          >
            <ShoppingBag className="h-[18px] w-[18px] sm:h-[19px] sm:w-[19px]" strokeWidth={1.6} />
            {(cart?.item_count || 0) > 0 && (
              <span className="flex h-4 min-w-[16px] items-center justify-center rounded-full bg-forest px-1 text-[10px] font-medium text-ivory sm:h-5 sm:min-w-[20px]">
                {cart?.item_count}
              </span>
            )}
          </button>
        </div>
      </div>

      {/* Expandable Search Bar with Autocomplete (FR-SRC-02) */}
      {searchOpen && (
        <div className="border-t border-beige bg-surface">
          <div className="container-editorial py-4">
            <form onSubmit={handleSearchSubmit} className="relative mx-auto max-w-2xl">
              <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
              <input
                ref={searchInputRef}
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search swaddles, rompers, burp cloths, or SKUs..."
                className="input-editorial pl-10 pr-24"
              />
              <button
                type="button"
                onClick={() => setSearchOpen(false)}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-xs text-muted hover:text-ink"
              >
                Close
              </button>
            </form>

            {query.trim().length >= 2 && (suggestions.products.length > 0 || suggestions.categories.length > 0) && (
              <div className="mx-auto mt-4 max-w-2xl border-t border-beige pt-4">
                {suggestions.categories.length > 0 && (
                  <div className="mb-3 flex flex-wrap gap-2">
                    {suggestions.categories.map((cat) => (
                      <Link
                        key={cat.slug}
                        href={`/shop/${cat.slug}`}
                        onClick={() => setSearchOpen(false)}
                        className="rounded-sm bg-sage-soft px-3 py-1 text-xs text-forest hover:bg-beige"
                      >
                        {cat.name}
                      </Link>
                    ))}
                  </div>
                )}
                <div className="grid gap-2 sm:grid-cols-2">
                  {suggestions.products.slice(0, 4).map((p) => (
                    <Link
                      key={p.id}
                      href={`/product/${p.slug}`}
                      onClick={() => setSearchOpen(false)}
                      className="flex items-center gap-3 rounded-sm p-2 transition-colors hover:bg-ivory"
                    >
                      <img src={p.image} alt={p.image_alt} className="h-14 w-12 rounded-sm object-cover" />
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium text-ink">{p.name}</p>
                        <p className="text-xs text-muted">{formatMoney(p.price_from_minor, p.currency)}</p>
                      </div>
                    </Link>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Mobile Navigation Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-ink/40" onClick={() => setMobileOpen(false)} />
          <div className="relative z-10 flex w-80 max-w-[85vw] flex-col bg-ivory p-6 shadow-xl">
            <div className="mb-6 flex items-center justify-between border-b border-beige pb-4">
              <span className="font-serif text-xl text-forest">{brandName}</span>
              <button onClick={() => setMobileOpen(false)} aria-label="Close menu">
                <X className="h-5 w-5 text-ink" />
              </button>
            </div>
            <nav className="flex flex-col gap-1">
              {NAV_LINKS.map((link) => (
                <Link
                  key={link.href}
                  href={link.href}
                  onClick={() => setMobileOpen(false)}
                  className="flex items-center justify-between border-b border-beige/60 py-3 text-sm font-medium text-ink"
                >
                  {link.label}
                  <ChevronRight className="h-4 w-4 text-muted" />
                </Link>
              ))}
              <Link
                href="/certification"
                onClick={() => setMobileOpen(false)}
                className="flex items-center justify-between border-b border-beige/60 py-3 text-sm text-muted"
              >
                Certifications
                <ChevronRight className="h-4 w-4" />
              </Link>
              <Link
                href="/track"
                onClick={() => setMobileOpen(false)}
                className="flex items-center justify-between border-b border-beige/60 py-3 text-sm text-muted"
              >
                Track Order
                <ChevronRight className="h-4 w-4" />
              </Link>
              <Link
                href="/contact"
                onClick={() => setMobileOpen(false)}
                className="flex items-center justify-between py-3 text-sm text-muted"
              >
                Contact Us
                <ChevronRight className="h-4 w-4" />
              </Link>
            </nav>
            <div className="mt-auto pt-6">
              <label className="label-editorial">Shipping Market</label>
              <select
                value={country}
                onChange={(e) => setCountry(e.target.value)}
                className="input-editorial"
              >
                {activeCountries.map((c) => (
                  <option key={c.code} value={c.code}>
                    {c.name} ({c.currency})
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>
      )}
    </header>
  );
}
