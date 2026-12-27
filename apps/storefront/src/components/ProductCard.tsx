"use client";

import React from "react";
import Link from "next/link";
import { ArrowUpRight, Heart, ShieldCheck } from "lucide-react";
import type { ProductCardData } from "@/lib/types";
import { formatMoney } from "@/lib/money";
import { useStore } from "@/components/StoreProvider";
import { Tilt3DCard } from "@/components/Motion3D";

export function ProductCard({ product }: { product: ProductCardData }) {
  const { wishlistIds, toggleWishlist } = useStore();
  const isSaved = wishlistIds.has(product.id);

  return (
    <Tilt3DCard maxTilt={6} className="group rounded-2xl">
      <article className="flex h-full flex-col rounded-2xl border border-beige/80 bg-surface p-2.5 shadow-card transition-shadow duration-300 group-hover:shadow-float sm:p-3">
        <div className="relative aspect-[3/4] w-full overflow-hidden rounded-xl bg-beige/35">
          <Link href={`/product/${product.slug}`} className="block h-full w-full">
            <img
              src={product.image || "/images/prod-swaddle-sage.jpg"}
              alt={product.image_alt || product.name}
              loading="lazy"
              className="h-full w-full object-cover transition-transform duration-700 ease-out group-hover:scale-[1.06]"
            />
          </Link>

          {/* Soft bottom gradient hover cue */}
          <div className="pointer-events-none absolute inset-x-0 bottom-0 h-20 bg-gradient-to-t from-forest/65 via-forest/20 to-transparent opacity-0 transition-opacity duration-300 group-hover:opacity-100" />
          <Link
            href={`/product/${product.slug}`}
            className="absolute bottom-3 left-3 right-3 flex translate-y-2 items-center justify-between rounded-full bg-ivory/95 px-3.5 py-2 font-mono text-[10px] font-medium uppercase tracking-[0.14em] text-forest opacity-0 shadow-pill backdrop-blur-sm transition-all duration-300 group-hover:translate-y-0 group-hover:opacity-100"
          >
            <span>Explore Piece</span>
            <ArrowUpRight className="h-3.5 w-3.5" />
          </Link>

          {/* Floating Badges */}
          <div
            className="pointer-events-none absolute left-2.5 top-2.5 flex flex-col gap-1.5"
            style={{ transform: "translateZ(20px)" }}
          >
            {!product.available && (
              <span className="rounded-full bg-ink/85 px-2.5 py-1 font-mono text-[9px] font-medium uppercase tracking-wider text-ivory">
                Sold Out
              </span>
            )}
            {product.available && product.badges?.[0] && (
              <span className="rounded-full bg-ivory/95 px-2.5 py-1 font-mono text-[9px] font-medium uppercase tracking-wider text-forest shadow-sm backdrop-blur-sm">
                {product.badges[0]}
              </span>
            )}
          </div>

          {/* Wishlist toggle */}
          <button
            type="button"
            onClick={() => toggleWishlist(product.id)}
            aria-label={isSaved ? "Remove from wishlist" : "Add to wishlist"}
            style={{ transform: "translateZ(22px)" }}
            className="absolute right-2.5 top-2.5 flex h-8 w-8 items-center justify-center rounded-full bg-ivory/90 text-forest shadow-sm backdrop-blur-sm transition-all duration-200 hover:scale-110 hover:bg-ivory"
          >
            <Heart className={`h-4 w-4 transition-colors ${isSaved ? "fill-sage text-sage" : ""}`} strokeWidth={1.6} />
          </button>
        </div>

        <div className="mt-3.5 flex flex-1 flex-col justify-between px-1 pb-1">
          <div>
            <p className="font-mono text-[9px] uppercase tracking-[0.18em] text-muted">{product.category.name}</p>
            <Link
              href={`/product/${product.slug}`}
              className="mt-1 block font-serif text-xl font-normal leading-snug text-ink transition-colors hover:text-forest"
            >
              {product.name}
            </Link>
          </div>

          <div className="mt-2.5 flex items-center justify-between gap-2 border-t border-beige/60 pt-2.5">
            <div className="flex items-baseline gap-2 font-mono text-xs">
              <span className="font-medium text-forest">
                {product.price_varies ? "From " : ""}
                {formatMoney(product.price_from_minor, product.currency)}
              </span>
              {product.compare_at_minor && product.compare_at_minor > product.price_from_minor && (
                <span className="text-[11px] text-muted line-through">
                  {formatMoney(product.compare_at_minor, product.currency)}
                </span>
              )}
            </div>
            {product.has_verified_cert && (
              <span
                title="Linked verified demo certificate record"
                className="inline-flex items-center gap-1 rounded-full bg-sage-soft px-2 py-0.5 font-mono text-[9px] uppercase tracking-wider text-forest"
              >
                <ShieldCheck className="h-3 w-3 text-sage" /> Verified
              </span>
            )}
          </div>
        </div>
      </article>
    </Tilt3DCard>
  );
}
