"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, ShieldCheck, Wind, Gift, RotateCcw, Star, Sparkles } from "lucide-react";
import { useStore } from "@/components/StoreProvider";
import { apiFetch } from "@/lib/api";
import type { Category, ProductCardData } from "@/lib/types";
import { ProductCard } from "@/components/ProductCard";
import {
  FabricSwatch3D,
  MarqueeRibbon,
  ScrollReveal3D,
  Tilt3DCard,
} from "@/components/Motion3D";

export default function HomePage() {
  const { config, country } = useStore();
  const [categories, setCategories] = useState<Category[]>([]);
  const [bestsellers, setBestsellers] = useState<ProductCardData[]>([]);
  const [newArrivals, setNewArrivals] = useState<ProductCardData[]>([]);
  const [loading, setLoading] = useState(true);
  const [heroOffset, setHeroOffset] = useState({ x: 0, y: 0 });

  useEffect(() => {
    setLoading(true);
    Promise.all([
      apiFetch<{ items: Category[] }>("/categories/"),
      apiFetch<{ items: ProductCardData[] }>(`/products/?bestsellers=true&country=${country}&page_size=4`),
      apiFetch<{ items: ProductCardData[] }>(`/products/?sort=newest&country=${country}&page_size=4`),
    ])
      .then(([cats, best, newest]) => {
        setCategories(cats.items || []);
        setBestsellers(best.items || []);
        setNewArrivals(newest.items || []);
      })
      .catch(() => null)
      .finally(() => setLoading(false));
  }, [country]);

  const hero = config?.hero;

  const handleHeroMouseMove = (e: React.MouseEvent<HTMLElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const x = (e.clientX - rect.left) / rect.width - 0.5;
    const y = (e.clientY - rect.top) / rect.height - 0.5;
    setHeroOffset({ x, y });
  };

  const handleHeroMouseLeave = () => {
    setHeroOffset({ x: 0, y: 0 });
  };

  return (
    <div className="overflow-x-clip bg-ivory">
      {/* 1. Interactive 3D Parallax Hero Stage */}
      <section
        onMouseMove={handleHeroMouseMove}
        onMouseLeave={handleHeroMouseLeave}
        className="relative overflow-hidden bg-beige/40"
      >
        <div className="relative min-h-[560px] w-full sm:min-h-[640px] lg:min-h-[720px]">
          {/* Deep drifting photographic backdrop */}
          <img
            src={hero?.image_url || "/images/hero-banner.jpg"}
            alt="Sleeping newborn gently wrapped in a soft sage and ivory organic cotton muslin swaddle"
            className="absolute inset-0 h-full w-full object-cover object-center transition-transform duration-300 ease-out"
            style={{
              transform: `scale(1.06) translate3d(${(-heroOffset.x * 18).toFixed(1)}px, ${(-heroOffset.y * 12).toFixed(1)}px, 0)`,
            }}
          />

          {/* Sculpted warm ivory readability veil */}
          <div className="absolute inset-0 bg-gradient-to-r from-ivory/95 via-ivory/82 to-ivory/40 lg:via-ivory/55 lg:to-transparent" />
          <div className="absolute inset-x-0 bottom-0 h-28 bg-gradient-to-t from-ivory/85 via-ivory/25 to-transparent" />

          {/* Ambient glowing organic orb */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -left-24 top-20 h-72 w-72 rounded-full bg-sage/20 blur-3xl animate-pulse-soft"
          />

          <div className="container-editorial relative grid min-h-[560px] items-center gap-10 sm:min-h-[640px] lg:min-h-[720px] lg:grid-cols-12">
            {/* Editorial Copy */}
            <div className="py-16 lg:col-span-7">
              <div className="inline-flex items-center gap-2 rounded-full border border-forest/15 bg-ivory/85 px-3.5 py-1.5 font-mono text-[10px] font-medium uppercase tracking-[0.2em] text-forest shadow-sm backdrop-blur-md">
                <Sparkles className="h-3 w-3 text-clay" />
                {hero?.eyebrow || "Calm, Honest Baby Essentials"}
              </div>
              <h1 className="mt-5 font-serif text-4xl font-normal leading-[1.03] tracking-[-0.02em] text-forest sm:text-5xl lg:text-[4.25rem]">
                {hero?.headline ? (
                  hero.headline.split(/\s+/).map((word, idx, arr) => {
                    const clean = word.toLowerCase().replace(/[^a-z]/g, "");
                    const isAccent = clean === "complete" || (idx === arr.length - 1 && !arr.some((w) => w.toLowerCase().replace(/[^a-z]/g, "") === "complete"));
                    return (
                      <React.Fragment key={idx}>
                        {isAccent ? <em className="italic text-sage">{word}</em> : word}
                        {idx < arr.length - 1 ? " " : ""}
                      </React.Fragment>
                    );
                  })
                ) : (
                  <>
                    Breathable softness crafted with{" "}
                    <em className="italic text-sage">complete</em> transparency.
                  </>
                )}
              </h1>
              <p className="mt-5 max-w-md text-[15px] leading-relaxed text-ink/80 sm:text-base">
                {hero?.subheadline ||
                  "Airy organic muslin swaddles, gentle newborn layers, and plastic-free gift sets — built around verifiable proof of what touches your baby's skin."}
              </p>
              <div className="mt-8 flex flex-wrap items-center gap-4">
                <Link href={hero?.cta_link || "/shop"} className="btn-primary">
                  {hero?.cta_label || "Shop Collection"} <ArrowRight className="h-3.5 w-3.5" />
                </Link>
                <Link href={hero?.secondary_cta_link || "/materials"} className="btn-secondary">
                  {hero?.secondary_cta_label || "Explore Materials"}
                </Link>
              </div>
              <p className="mt-6 font-mono text-[10px] uppercase tracking-[0.16em] text-muted">
                Organic certification shown only after verified record check
              </p>
            </div>

            {/* Foreground Floating 3D Atelier Cards (Desktop) */}
            <div
              className="relative hidden h-[470px] lg:col-span-5 lg:block"
              style={{ perspective: "1200px" }}
            >
              {/* Primary Floating Swaddle Card */}
              <div
                className="animate-float-slow absolute right-0 top-2 w-60 transition-transform duration-300 ease-out"
                style={{
                  transform: `translate3d(${(heroOffset.x * 26).toFixed(1)}px, ${(heroOffset.y * 20).toFixed(1)}px, 40px) rotateY(${(-10 + heroOffset.x * 16).toFixed(1)}deg) rotateX(${(4 - heroOffset.y * 10).toFixed(1)}deg)`,
                  transformStyle: "preserve-3d",
                }}
              >
                <Link
                  href="/product/sage-muslin-swaddle"
                  className="block overflow-hidden rounded-3xl border border-white/75 bg-ivory/85 p-3 shadow-float backdrop-blur-md transition-shadow hover:shadow-2xl"
                >
                  <div className="aspect-[4/5] overflow-hidden rounded-2xl bg-beige/40">
                    <img
                      src="/images/prod-swaddle-sage.jpg"
                      alt="Sage Muslin Swaddle preview"
                      className="h-full w-full object-cover"
                    />
                  </div>
                  <div className="mt-3 flex items-center justify-between px-1">
                    <div>
                      <p className="font-mono text-[9px] uppercase tracking-[0.16em] text-muted">
                        Signature Piece
                      </p>
                      <p className="font-serif text-base text-forest">Sage Swaddle</p>
                    </div>
                    <span className="flex h-8 w-8 items-center justify-center rounded-full bg-forest text-ivory">
                      <ArrowRight className="h-3.5 w-3.5" />
                    </span>
                  </div>
                </Link>
              </div>

              {/* Secondary Floating Weave Spec Card */}
              <div
                className="animate-float-reverse absolute bottom-0 left-0 w-52 rounded-2xl border border-white/80 bg-ivory/95 p-4 shadow-pill backdrop-blur-md transition-transform duration-300 ease-out"
                style={{
                  transform: `translate3d(${(heroOffset.x * 34).toFixed(1)}px, ${(heroOffset.y * 24).toFixed(1)}px, 70px) rotateY(${(8 + heroOffset.x * 12).toFixed(1)}deg)`,
                }}
              >
                <div className="flex items-center gap-2.5">
                  <span className="flex h-9 w-9 items-center justify-center rounded-full bg-sage-soft text-forest">
                    <Wind className="h-4 w-4" strokeWidth={1.6} />
                  </span>
                  <div>
                    <p className="font-mono text-[9px] uppercase tracking-[0.16em] text-muted">
                      Weave Architecture
                    </p>
                    <p className="font-serif text-sm font-medium text-forest">Airy 2-Ply Gauze</p>
                  </div>
                </div>
                <div className="mt-3 flex items-center justify-between border-t border-beige/80 pt-2.5 font-mono text-[9px] uppercase tracking-wider text-sage">
                  <span>Pre-Washed</span>
                  <span>Claim Gated</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 2. Infinite Kinetic Marquee Ribbon */}
      <MarqueeRibbon
        items={[
          "Airy Double-Gauze Muslin",
          "Honest Claim Gate",
          "Pre-Washed For Softness",
          "Plastic-Free Gift Boxes",
          "Traceable Demo Records",
          "Gentle On Newborn Skin",
        ]}
      />

      {/* 3. Trust Pillars with 3D Scroll Reveal */}
      <section className="border-b border-beige bg-surface">
        <div className="container-editorial grid grid-cols-2 gap-4 py-8 lg:grid-cols-4 lg:gap-6">
          {[
            { icon: Wind, title: "Airy Double-Gauze", desc: "Breathable open-weave cotton that softens with every wash" },
            { icon: ShieldCheck, title: "Verified Claim Gate", desc: "Certificates shown strictly when verified & unexpired" },
            { icon: Gift, title: "Gift-Ready Boxes", desc: "Plastic-free wrap, notes, and price-free packing slips" },
            { icon: RotateCcw, title: "Thoughtful Returns", desc: "Proposed 15-day window on unused, tagged essentials" },
          ].map(({ icon: Icon, title, desc }, i) => (
            <ScrollReveal3D key={title} delayMs={i * 70}>
              <div className="flex h-full items-start gap-3 rounded-2xl border border-transparent p-3 transition-all duration-300 hover:border-beige hover:bg-ivory/70">
                <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-sage-soft text-forest">
                  <Icon className="h-4 w-4" strokeWidth={1.6} />
                </span>
                <div>
                  <p className="font-mono text-[10px] font-medium uppercase tracking-[0.14em] text-forest">{title}</p>
                  <p className="mt-1 text-xs leading-relaxed text-muted">{desc}</p>
                </div>
              </div>
            </ScrollReveal3D>
          ))}
        </div>
      </section>

      {/* 4. Featured Categories — Arched 3D Boutique Frames */}
      <section className="container-editorial py-20 lg:py-28">
        <ScrollReveal3D>
          <div className="flex flex-col items-start justify-between gap-4 sm:flex-row sm:items-end">
            <div>
              <p className="section-eyebrow">
                <span className="h-px w-6 bg-sage" /> Curated Wardrobe
              </p>
              <h2 className="section-heading mt-2.5">Shop by category</h2>
            </div>
            <Link href="/shop" className="btn-ghost">
              View all essentials <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </ScrollReveal3D>

        <div className="mt-12 grid grid-cols-2 gap-5 lg:grid-cols-4 lg:gap-7">
          {categories.map((cat, idx) => (
            <ScrollReveal3D key={cat.id} delayMs={idx * 80}>
              <Tilt3DCard maxTilt={7} className="group rounded-b-2xl rounded-t-[999px]">
                <Link href={`/shop/${cat.slug}`} className="block">
                  <div className="relative aspect-[3/4] overflow-hidden rounded-b-2xl rounded-t-[999px] border border-beige bg-beige/40 p-2 shadow-card transition-shadow duration-300 group-hover:shadow-float">
                    <div className="h-full w-full overflow-hidden rounded-b-xl rounded-t-[999px]">
                      <img
                        src={cat.image_url}
                        alt={cat.name}
                        loading="lazy"
                        className="h-full w-full object-cover transition-transform duration-700 ease-out group-hover:scale-[1.07]"
                      />
                    </div>
                  </div>
                  <div className="mt-4 flex items-baseline justify-between px-1">
                    <h3 className="font-serif text-xl font-normal text-forest transition-colors group-hover:text-sage sm:text-2xl">
                      {cat.name}
                    </h3>
                    <span className="font-mono text-[10px] uppercase tracking-wider text-muted">
                      {cat.product_count} {cat.product_count === 1 ? "item" : "items"}
                    </span>
                  </div>
                </Link>
              </Tilt3DCard>
            </ScrollReveal3D>
          ))}
        </div>
      </section>

      {/* 5. Best Sellers — 3D Tilt Product Cards */}
      <section className="border-t border-beige bg-surface py-20 lg:py-28">
        <div className="container-editorial">
          <ScrollReveal3D>
            <div className="flex flex-col items-start justify-between gap-4 sm:flex-row sm:items-end">
              <div>
                <p className="section-eyebrow">
                  <span className="h-px w-6 bg-sage" /> Most Loved
                </p>
                <h2 className="section-heading mt-2.5">Everyday best sellers</h2>
              </div>
              <Link href="/shop?sort=featured" className="btn-ghost">
                Shop all <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </ScrollReveal3D>

          <div className="mt-12 grid grid-cols-2 gap-4 sm:gap-5 lg:grid-cols-4 lg:gap-6">
            {loading
              ? Array.from({ length: 4 }).map((_, i) => (
                  <div key={i} className="animate-pulse rounded-2xl border border-beige p-3">
                    <div className="aspect-[3/4] rounded-xl bg-beige/60" />
                    <div className="mt-3 h-3 w-20 rounded bg-beige/60" />
                    <div className="mt-2 h-5 w-36 rounded bg-beige/60" />
                  </div>
                ))
              : bestsellers.map((product) => <ProductCard key={product.id} product={product} />)}
          </div>
        </div>
      </section>

      {/* 6. Signature Interactive 3D Double-Gauze Weave Explorer */}
      <section className="relative border-t border-beige bg-ivory py-20 lg:py-28">
        <div className="container-editorial">
          <ScrollReveal3D>
            <FabricSwatch3D />
          </ScrollReveal3D>
        </div>
      </section>

      {/* 7. Organic Materials Editorial Macro Band */}
      <section className="border-t border-beige bg-surface py-20 lg:py-28">
        <div className="container-editorial grid items-center gap-12 lg:grid-cols-12 lg:gap-16">
          <ScrollReveal3D className="lg:col-span-6">
            <Tilt3DCard maxTilt={5} className="rounded-3xl">
              <div className="relative overflow-hidden rounded-3xl border border-beige bg-beige/40 p-2.5 shadow-soft">
                <div className="aspect-[4/3] overflow-hidden rounded-2xl">
                  <img
                    src="/images/story-weave.jpg"
                    alt="Macro close-up of airy breathable double-gauze cotton muslin weave in soft daylight"
                    loading="lazy"
                    className="h-full w-full object-cover"
                  />
                </div>
                <div className="absolute bottom-5 left-5 rounded-full border border-white/70 bg-ivory/90 px-4 py-1.5 font-mono text-[10px] uppercase tracking-[0.16em] text-forest shadow-pill backdrop-blur-md">
                  Macro Weave Study · Daylight
                </div>
              </div>
            </Tilt3DCard>
          </ScrollReveal3D>
          <ScrollReveal3D delayMs={100} className="lg:col-span-6">
            <p className="section-eyebrow">
              <span className="h-px w-6 bg-sage" /> Our Fabric
            </p>
            <h2 className="section-heading mt-3">
              Open-weave muslin that <em className="italic text-sage">breathes</em> with your baby.
            </h2>
            <p className="mt-5 text-[15px] leading-relaxed text-ink/80">
              We focus on calm, unhurried textiles rather than overflowing collections. Every swaddle
              and kimono layer begins with airy double-gauze cotton muslin — prized by parents for
              gentle temperature comfort and a drape that grows softer with every wash.
            </p>
            <p className="mt-4 text-sm leading-relaxed text-muted">
              Supplier-dependent specifications such as exact GSM weight and final dimensions are
              kept clearly marked as pending until physical samples pass inspection.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-6">
              <Link href="/materials" className="btn-primary">
                Read Our Material Story
              </Link>
              <Link href="/care-guide" className="btn-ghost">
                Washing & Care Guide <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </ScrollReveal3D>
        </div>
      </section>

      {/* 8. Certification Transparency Band */}
      <section className="relative overflow-hidden border-y border-beige bg-sage-soft/55 py-20 lg:py-24">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-28 top-10 h-80 w-80 rounded-full bg-sage/15 blur-3xl"
        />
        <div className="container-editorial relative grid items-center gap-10 lg:grid-cols-12">
          <ScrollReveal3D className="lg:col-span-7">
            <p className="section-eyebrow">
              <span className="h-px w-6 bg-sage" /> Honest Claims Policy
            </p>
            <h2 className="section-heading mt-2.5">
              Proof <em className="italic text-sage">before</em> promises.
            </h2>
            <p className="mt-4 max-w-xl text-[15px] leading-relaxed text-ink/80">
              In baby textiles, words like &ldquo;organic&rdquo; and &ldquo;natural&rdquo; are easy to print and hard to
              verify. Our platform enforces a strict automated <strong>Certification Claim Gate</strong>:
              a GOTS certificate block appears on a product page only when the supplier licence and
              transaction certificate are verified and unexpired in our database.
            </p>
            <div className="mt-7">
              <Link href="/certification" className="btn-secondary">
                View Certification Standards & Records <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </ScrollReveal3D>
          <div className="grid gap-4 sm:grid-cols-3 lg:col-span-5 lg:grid-cols-1">
            {[
              { label: "01 · Supplier Verification", text: "Valid licence and product scope reviewed before onboarding." },
              { label: "02 · Batch Transaction Certs", text: "Certificates tracked per shipment with 30-day expiry alerts." },
              { label: "03 · Automatic Claim Gate", text: "Expired or pending records automatically hide on the storefront." },
            ].map((item, i) => (
              <ScrollReveal3D key={item.label} delayMs={i * 90}>
                <Tilt3DCard maxTilt={5} className="rounded-2xl">
                  <div className="rounded-2xl border border-sage/20 bg-surface/95 p-5 shadow-card backdrop-blur-sm">
                    <p className="font-mono text-[10px] font-medium uppercase tracking-[0.16em] text-forest">
                      {item.label}
                    </p>
                    <p className="mt-1.5 text-sm text-muted">{item.text}</p>
                  </div>
                </Tilt3DCard>
              </ScrollReveal3D>
            ))}
          </div>
        </div>
      </section>

      {/* 9. New Arrivals */}
      <section className="container-editorial py-20 lg:py-28">
        <ScrollReveal3D>
          <div className="flex flex-col items-start justify-between gap-4 sm:flex-row sm:items-end">
            <div>
              <p className="section-eyebrow">
                <span className="h-px w-6 bg-sage" /> Freshly Woven
              </p>
              <h2 className="section-heading mt-2.5">New arrivals</h2>
            </div>
            <Link href="/shop?sort=newest" className="btn-ghost">
              Explore all <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </ScrollReveal3D>

        <div className="mt-12 grid grid-cols-2 gap-4 sm:gap-5 lg:grid-cols-4 lg:gap-6">
          {newArrivals.map((product) => (
            <ProductCard key={product.id} product={product} />
          ))}
        </div>
      </section>

      {/* 10. Gift Collections Split Band */}
      <section className="border-t border-beige bg-beige/35 py-20 lg:py-28">
        <div className="container-editorial grid items-center gap-12 lg:grid-cols-12">
          <ScrollReveal3D className="order-2 lg:order-1 lg:col-span-5">
            <p className="section-eyebrow">
              <span className="h-px w-6 bg-sage" /> Thoughtful Gifting
            </p>
            <h2 className="section-heading mt-3">
              Wrapped calmly, ready for <em className="italic text-sage">baby showers.</em>
            </h2>
            <p className="mt-5 text-[15px] leading-relaxed text-ink/80">
              Our curated Newborn Welcome Box arrives in an unbleached kraft keepsake box tied with
              sage linen ribbon. Add a personal plain-text note (up to 250 characters) and gift
              wrapping at checkout — packing slips automatically hide all prices.
            </p>
            <div className="mt-8">
              <Link href="/shop/gift-sets" className="btn-primary">
                Shop Gift Sets <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </ScrollReveal3D>
          <ScrollReveal3D delayMs={100} className="order-1 lg:order-2 lg:col-span-7">
            <Tilt3DCard maxTilt={5} className="rounded-3xl">
              <div className="relative overflow-hidden rounded-3xl border border-beige bg-surface p-2.5 shadow-soft">
                <div className="aspect-[4/3] overflow-hidden rounded-2xl bg-beige/50">
                  <img
                    src="/images/story-nursery.jpg"
                    alt="Calm sunlit modern nursery corner with organic muslin baby blanket and woven basket"
                    loading="lazy"
                    className="h-full w-full object-cover"
                  />
                </div>
                <div className="hidden rounded-2xl border border-white/80 bg-ivory/95 px-4 py-3 shadow-pill backdrop-blur-md sm:block sm:absolute sm:bottom-6 sm:right-6">
                  <p className="font-mono text-[9px] uppercase tracking-[0.16em] text-muted">
                    Complimentary Touch
                  </p>
                  <p className="mt-0.5 font-serif text-sm italic text-forest">
                    &ldquo;Welcome to the world, little one.&rdquo;
                  </p>
                </div>
              </div>
            </Tilt3DCard>
          </ScrollReveal3D>
        </div>
      </section>

      {/* 11. Verified Parent Reviews */}
      <section className="bg-surface py-20 lg:py-28">
        <div className="container-editorial">
          <ScrollReveal3D>
            <div className="mx-auto max-w-xl text-center">
              <p className="section-eyebrow">
                <span className="h-px w-6 bg-sage" /> Verified Buyers <span className="h-px w-6 bg-sage" />
              </p>
              <h2 className="section-heading mt-2.5">Notes from early families</h2>
              <p className="mt-3 text-sm text-muted">
                Reviews may only be submitted by customers with a delivered order and are moderated before publishing.
              </p>
            </div>
          </ScrollReveal3D>

          <div className="mt-12 grid gap-6 md:grid-cols-3">
            {[
              {
                quote: "We washed these three times before bringing baby home and they genuinely get softer each wash. The neutral sage and ivory shades match our whole nursery calmly.",
                author: "Verified Demo Buyer",
                item: "Essential Swaddle 3-Pack",
              },
              {
                quote: "Ordered the box for my sister's baby shower. The weave feels airy yet substantial and packaging was completely plastic-free. Shipping arrived earlier than expected.",
                author: "Verified Demo Buyer",
                item: "The Newborn Welcome Box",
              },
              {
                quote: "Very gentle fabric with no harsh smells out of the box. I appreciate seeing honest care instructions and pending verification notes instead of vague claims.",
                author: "Verified Demo Buyer",
                item: "Sage Muslin Swaddle",
              },
            ].map((rev, i) => (
              <ScrollReveal3D key={i} delayMs={i * 90}>
                <Tilt3DCard maxTilt={5} className="h-full rounded-3xl">
                  <div className="flex h-full flex-col justify-between rounded-3xl border border-beige bg-ivory p-7 shadow-card transition-shadow hover:shadow-soft">
                    <div>
                      <div className="mb-4 flex gap-1 text-clay">
                        {Array.from({ length: 5 }).map((_, s) => (
                          <Star key={s} className="h-3.5 w-3.5 fill-clay" />
                        ))}
                      </div>
                      <p className="font-serif text-lg italic leading-relaxed text-ink">
                        &ldquo;{rev.quote}&rdquo;
                      </p>
                    </div>
                    <div className="mt-6 border-t border-beige pt-4">
                      <p className="font-mono text-[10px] font-medium uppercase tracking-[0.16em] text-forest">
                        {rev.author}
                      </p>
                      <p className="mt-0.5 text-xs text-muted">{rev.item}</p>
                    </div>
                  </div>
                </Tilt3DCard>
              </ScrollReveal3D>
            ))}
          </div>
        </div>
      </section>
    </div>
  );
}
