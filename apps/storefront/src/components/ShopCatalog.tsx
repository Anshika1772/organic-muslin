"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { SlidersHorizontal, X, ChevronLeft, ChevronRight, Search } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useStore } from "@/components/StoreProvider";
import type { Category, ProductCardData } from "@/lib/types";
import { ProductCard } from "@/components/ProductCard";

interface ShopCatalogProps {
  initialCategory?: string;
  initialQuery?: string;
  heading?: string;
  subheading?: string;
}

export function ShopCatalog({ initialCategory = "", initialQuery = "", heading, subheading }: ShopCatalogProps) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { country } = useStore();

  const [categories, setCategories] = useState<Category[]>([]);
  const [products, setProducts] = useState<ProductCardData[]>([]);
  const [facets, setFacets] = useState<{ sizes: string[]; colours: string[] }>({ sizes: [], colours: [] });
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [mobileFilterOpen, setMobileFilterOpen] = useState(false);

  const selectedSize = searchParams.get("size") || "";
  const selectedColour = searchParams.get("colour") || "";
  const sort = searchParams.get("sort") || "featured";
  const inStock = searchParams.get("in_stock") === "true";
  const page = Number(searchParams.get("page") || "1");
  const q = searchParams.get("q") || initialQuery;

  const updateParam = (key: string, value: string | null) => {
    const next = new URLSearchParams(searchParams.toString());
    if (value) next.set(key, value);
    else next.delete(key);
    if (key !== "page") next.set("page", "1");
    const base = initialCategory ? `/shop/${initialCategory}` : initialQuery !== "" ? "/search" : "/shop";
    router.push(`${base}?${next.toString()}`);
  };

  const clearAllFilters = () => {
    const base = initialCategory ? `/shop/${initialCategory}` : "/shop";
    router.push(base);
  };

  useEffect(() => {
    apiFetch<{ items: Category[] }>("/categories/").then((r) => setCategories(r.items)).catch(() => null);
  }, []);

  useEffect(() => {
    setLoading(true);
    const qs = new URLSearchParams();
    qs.set("country", country);
    qs.set("sort", sort);
    qs.set("page", String(page));
    qs.set("page_size", "24");
    if (initialCategory) qs.set("category", initialCategory);
    if (q) qs.set("q", q);
    if (selectedSize) qs.append("size", selectedSize);
    if (selectedColour) qs.append("colour", selectedColour);
    if (inStock) qs.set("in_stock", "true");

    apiFetch<{
      items: ProductCardData[];
      total: number;
      facets: { sizes: string[]; colours: string[] };
    }>(`/products/?${qs.toString()}`)
      .then((res) => {
        setProducts(res.items || []);
        setTotal(res.total || 0);
        setFacets(res.facets || { sizes: [], colours: [] });
      })
      .catch(() => setProducts([]))
      .finally(() => setLoading(false));
  }, [initialCategory, q, selectedSize, selectedColour, sort, inStock, page, country]);

  const activeCategoryObj = categories.find((c) => c.slug === initialCategory);
  const pageTitle = heading || activeCategoryObj?.name || (q ? `Search: “${q}”` : "Shop All Essentials");
  const pageDesc =
    subheading ||
    activeCategoryObj?.description ||
    "Breathable organic muslin swaddles, newborn apparel, everyday accessories, and plastic-free gift sets.";

  const totalPages = Math.max(1, Math.ceil(total / 24));
  const hasActiveFilters = Boolean(selectedSize || selectedColour || inStock);

  const FilterPanel = (
    <div className="space-y-8">
      {/* Categories */}
      <div>
        <h3 className="text-[11px] font-medium uppercase tracking-[0.18em] text-forest">Category</h3>
        <ul className="mt-3 space-y-2 text-sm">
          <li>
            <Link
              href="/shop"
              className={`block transition-colors ${!initialCategory ? "font-medium text-forest" : "text-muted hover:text-ink"}`}
            >
              All Essentials
            </Link>
          </li>
          {categories.map((cat) => (
            <li key={cat.id}>
              <Link
                href={`/shop/${cat.slug}`}
                className={`block transition-colors ${initialCategory === cat.slug ? "font-medium text-forest" : "text-muted hover:text-ink"}`}
              >
                {cat.name}
              </Link>
            </li>
          ))}
        </ul>
      </div>

      {/* Size */}
      {facets.sizes.length > 0 && (
        <div>
          <h3 className="text-[11px] font-medium uppercase tracking-[0.18em] text-forest">Size</h3>
          <div className="mt-3 flex flex-wrap gap-2">
            {facets.sizes.map((size) => {
              const active = selectedSize === size;
              return (
                <button
                  key={size}
                  onClick={() => updateParam("size", active ? null : size)}
                  className={`rounded-sm border px-3 py-1.5 text-xs transition-colors ${
                    active ? "border-forest bg-forest text-ivory" : "border-beige bg-surface text-ink hover:border-sage"
                  }`}
                >
                  {size}
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Colour */}
      {facets.colours.length > 0 && (
        <div>
          <h3 className="text-[11px] font-medium uppercase tracking-[0.18em] text-forest">Colour</h3>
          <div className="mt-3 flex flex-wrap gap-2">
            {facets.colours.map((colour) => {
              const active = selectedColour === colour;
              return (
                <button
                  key={colour}
                  onClick={() => updateParam("colour", active ? null : colour)}
                  className={`rounded-sm border px-3 py-1.5 text-xs transition-colors ${
                    active ? "border-forest bg-forest text-ivory" : "border-beige bg-surface text-ink hover:border-sage"
                  }`}
                >
                  {colour}
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Availability */}
      <div>
        <h3 className="text-[11px] font-medium uppercase tracking-[0.18em] text-forest">Availability</h3>
        <label className="mt-3 flex items-center gap-2 text-sm text-ink">
          <input
            type="checkbox"
            checked={inStock}
            onChange={(e) => updateParam("in_stock", e.target.checked ? "true" : null)}
            className="accent-forest"
          />
          In stock only
        </label>
      </div>

      {hasActiveFilters && (
        <button onClick={clearAllFilters} className="btn-ghost text-[11px]">
          Clear all filters
        </button>
      )}
    </div>
  );

  return (
    <div className="container-editorial py-12 lg:py-16">
      {/* Breadcrumb */}
      <nav aria-label="Breadcrumb" className="mb-6 text-xs text-muted">
        <Link href="/" className="hover:text-forest">Home</Link>
        <span className="mx-2">/</span>
        <Link href="/shop" className="hover:text-forest">Shop</Link>
        {activeCategoryObj && (
          <>
            <span className="mx-2">/</span>
            <span className="text-ink">{activeCategoryObj.name}</span>
          </>
        )}
      </nav>

      {/* Header */}
      <div className="max-w-2xl">
        <h1 className="font-serif text-4xl font-normal text-forest lg:text-5xl">{pageTitle}</h1>
        <p className="mt-3 text-sm leading-relaxed text-muted">{pageDesc}</p>
      </div>

      {/* Controls Bar */}
      <div className="mt-10 flex items-center justify-between border-y border-beige py-3.5">
        <div className="flex items-center gap-4">
          <button
            onClick={() => setMobileFilterOpen(true)}
            className="inline-flex items-center gap-2 text-xs font-medium uppercase tracking-wider text-forest lg:hidden"
          >
            <SlidersHorizontal className="h-4 w-4" /> Filters
          </button>
          <p className="text-xs text-muted">
            {loading ? "Loading..." : `${total} ${total === 1 ? "product" : "products"}`}
          </p>
        </div>

        <label className="flex items-center gap-2 text-xs text-muted">
          <span className="hidden sm:inline">Sort by</span>
          <select
            aria-label="Sort products"
            value={sort}
            onChange={(e) => updateParam("sort", e.target.value)}
            className="rounded-sm border border-beige bg-surface px-3 py-1.5 text-xs text-ink focus:border-sage focus:outline-none"
          >
            <option value="featured">Featured</option>
            <option value="newest">Newest</option>
            <option value="price_asc">Price: Low to High</option>
            <option value="price_desc">Price: High to Low</option>
          </select>
        </label>
      </div>

      {/* Main Grid */}
      <div className="mt-10 grid gap-10 lg:grid-cols-12">
        {/* Desktop Sidebar */}
        <aside className="hidden lg:col-span-3 lg:block">{FilterPanel}</aside>

        {/* Product Grid */}
        <div className="lg:col-span-9">
          {loading ? (
            <div className="grid grid-cols-2 gap-6 md:grid-cols-3">
              {Array.from({ length: 6 }).map((_, i) => (
                <div key={i} className="animate-pulse">
                  <div className="aspect-[3/4] rounded-sm bg-beige/60" />
                  <div className="mt-3 h-4 w-24 rounded bg-beige/60" />
                  <div className="mt-2 h-5 w-36 rounded bg-beige/60" />
                </div>
              ))}
            </div>
          ) : products.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-sm border border-beige bg-surface px-6 py-20 text-center">
              <Search className="mb-4 h-9 w-9 text-oat" strokeWidth={1.2} />
              <h2 className="font-serif text-2xl text-forest">No matching essentials found</h2>
              <p className="mt-2 max-w-sm text-sm text-muted">
                Try clearing a filter or searching for &ldquo;swaddle&rdquo;, &ldquo;romper&rdquo;, &ldquo;burp&rdquo;, or &ldquo;gift&rdquo;.
              </p>
              <div className="mt-6 flex flex-wrap justify-center gap-3">
                <button onClick={clearAllFilters} className="btn-primary">
                  Clear Filters
                </button>
                <Link href="/shop/swaddles" className="btn-secondary">
                  Browse Swaddles
                </Link>
              </div>
            </div>
          ) : (
            <>
              <div className="grid grid-cols-2 gap-5 md:grid-cols-3 lg:gap-7">
                {products.map((product) => (
                  <ProductCard key={product.id} product={product} />
                ))}
              </div>

              {totalPages > 1 && (
                <div className="mt-12 flex items-center justify-center gap-4">
                  <button
                    disabled={page <= 1}
                    onClick={() => updateParam("page", String(page - 1))}
                    className="btn-secondary px-4 py-2"
                  >
                    <ChevronLeft className="h-4 w-4" /> Prev
                  </button>
                  <span className="text-xs text-muted">
                    Page {page} of {totalPages}
                  </span>
                  <button
                    disabled={page >= totalPages}
                    onClick={() => updateParam("page", String(page + 1))}
                    className="btn-secondary px-4 py-2"
                  >
                    Next <ChevronRight className="h-4 w-4" />
                  </button>
                </div>
              )}
            </>
          )}
        </div>
      </div>

      {/* Mobile Filter Drawer */}
      {mobileFilterOpen && (
        <div className="fixed inset-0 z-50 flex items-end lg:hidden">
          <div className="fixed inset-0 bg-ink/40" onClick={() => setMobileFilterOpen(false)} />
          <div className="relative z-10 max-h-[82vh] w-full overflow-y-auto rounded-t-md bg-ivory p-6 shadow-xl">
            <div className="mb-6 flex items-center justify-between border-b border-beige pb-3">
              <h2 className="font-serif text-xl text-forest">Filters</h2>
              <button onClick={() => setMobileFilterOpen(false)} aria-label="Close filters">
                <X className="h-5 w-5" />
              </button>
            </div>
            {FilterPanel}
            <button onClick={() => setMobileFilterOpen(false)} className="btn-primary mt-8 w-full">
              Show {total} Results
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
