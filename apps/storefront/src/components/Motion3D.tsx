"use client";

import React, { useEffect, useRef, useState } from "react";
import { Layers, Sparkles, Wind, Droplets } from "lucide-react";

/**
 * Interactive 3D perspective tilt card with pointer-tracking silk sheen.
 * GPU-composited pure CSS 3D (60fps, zero WebGL failures, touch/reduced-motion safe).
 */
export function Tilt3DCard({
  children,
  className = "",
  maxTilt = 8,
  glare = true,
}: {
  children: React.ReactNode;
  className?: string;
  maxTilt?: number;
  glare?: boolean;
}) {
  const cardRef = useRef<HTMLDivElement>(null);
  const [style, setStyle] = useState<React.CSSProperties>({});
  const [sheen, setSheen] = useState<{ x: number; y: number; o: number }>({ x: 50, y: 50, o: 0 });

  const handleMove = (e: React.MouseEvent<HTMLDivElement>) => {
    const el = cardRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const px = (e.clientX - rect.left) / rect.width;
    const py = (e.clientY - rect.top) / rect.height;
    const rotY = (px - 0.5) * maxTilt * 2;
    const rotX = (0.5 - py) * maxTilt * 2;

    setStyle({
      transform: `perspective(1100px) rotateX(${rotX.toFixed(2)}deg) rotateY(${rotY.toFixed(2)}deg) translateZ(6px)`,
      transition: "transform 110ms ease-out",
    });
    if (glare) {
      setSheen({ x: px * 100, y: py * 100, o: 1 });
    }
  };

  const handleLeave = () => {
    setStyle({
      transform: "perspective(1100px) rotateX(0deg) rotateY(0deg) translateZ(0px)",
      transition: "transform 520ms cubic-bezier(0.22, 1, 0.36, 1)",
    });
    setSheen((prev) => ({ ...prev, o: 0 }));
  };

  return (
    <div
      ref={cardRef}
      onMouseMove={handleMove}
      onMouseLeave={handleLeave}
      style={style}
      className={`relative preserve-3d will-change-transform ${className}`}
    >
      {children}
      {glare && (
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 rounded-[inherit] transition-opacity duration-300"
          style={{
            opacity: sheen.o,
            background: `radial-gradient(circle at ${sheen.x}% ${sheen.y}%, rgba(255, 255, 255, 0.28), transparent 60%)`,
          }}
        />
      )}
    </div>
  );
}

/**
 * Scroll-triggered subtle 3D fold-in reveal.
 * Defaults to visible if IntersectionObserver isn't supported.
 */
export function ScrollReveal3D({
  children,
  className = "",
  delayMs = 0,
}: {
  children: React.ReactNode;
  className?: string;
  delayMs?: number;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (typeof IntersectionObserver === "undefined") {
      setVisible(true);
      return;
    }
    const io = new IntersectionObserver(
      (entries) => {
        if (entries[0]?.isIntersecting) {
          setVisible(true);
          io.disconnect();
        }
      },
      { threshold: 0.01, rootMargin: "220px 0px 220px 0px" }
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  return (
    <div
      ref={ref}
      style={{ transitionDelay: `${delayMs}ms` }}
      className={`reveal-3d ${visible ? "is-visible" : ""} ${className}`}
    >
      {children}
    </div>
  );
}

/**
 * Infinite kinetic textile marquee ribbon — pauses softly on hover.
 */
export function MarqueeRibbon({ items }: { items: string[] }) {
  const loop = [...items, ...items, ...items, ...items];
  return (
    <div className="marquee-wrap relative overflow-hidden border-y border-forest/15 bg-forest py-3.5 text-ivory">
      <div className="marquee-track flex w-max animate-marquee items-center gap-10 whitespace-nowrap">
        {loop.map((text, idx) => (
          <span key={idx} className="inline-flex items-center gap-10 font-mono text-[10px] uppercase tracking-[0.24em] text-ivory/90">
            <span>{text}</span>
            <span className="h-1.5 w-1.5 rounded-full bg-clay" aria-hidden="true" />
          </span>
        ))}
      </div>
    </div>
  );
}

/**
 * Signature Interactive 3D Double-Gauze Muslin Layer Visualizer.
 * Lets visitors rotate a stacked 3-layer woven fabric block in 3D space,
 * switch botanical dye swatches, and explode the layers apart to inspect breathability.
 */
const SWATCHES = [
  {
    id: "sage",
    name: "Misty Sage",
    swatchHex: "#8EA496",
    top: "linear-gradient(135deg, #A9BCAF 0%, #869E8F 55%, #758E7F 100%)",
    mid: "linear-gradient(135deg, #DAE4DC 0%, #C7D4C9 100%)",
    base: "linear-gradient(135deg, #95AD9E 0%, #6F887A 100%)",
    note: "Calming botanical tone dyed gently for neutral nurseries.",
  },
  {
    id: "ivory",
    name: "Warm Ivory",
    swatchHex: "#F2ECE0",
    top: "linear-gradient(135deg, #FAF6EE 0%, #EEE5D4 58%, #E4D8C2 100%)",
    mid: "linear-gradient(135deg, #FFFDF9 0%, #F1E9DC 100%)",
    base: "linear-gradient(135deg, #ECE2D1 0%, #DCCEB8 100%)",
    note: "Closest to raw unbleached cotton drape and daylight warmth.",
  },
  {
    id: "oat",
    name: "Toasted Oat",
    swatchHex: "#D5C2A8",
    top: "linear-gradient(135deg, #E2D1BA 0%, #CCB69A 55%, #BE9F80 100%)",
    mid: "linear-gradient(135deg, #F0E6D8 0%, #E0D0BC 100%)",
    base: "linear-gradient(135deg, #D3BC9F 0%, #B89D7E 100%)",
    note: "Warm heirloom neutral that pairs effortlessly with sage and ivory.",
  },
  {
    id: "eucalyptus",
    name: "Deep Eucalyptus",
    swatchHex: "#557164",
    top: "linear-gradient(135deg, #6E8C7D 0%, #506C5F 55%, #3E584C 100%)",
    mid: "linear-gradient(135deg, #B9CBC1 0%, #9BB0A5 100%)",
    base: "linear-gradient(135deg, #5F7C6E 0%, #3A5347 100%)",
    note: "Grounded forest-leaf shade inspired by sunlit botanical prints.",
  },
];

export function FabricSwatch3D() {
  const [selected, setSelected] = useState(SWATCHES[0]);
  const [exploded, setExploded] = useState(true);
  const [tilt, setTilt] = useState({ rx: 52, rz: -28 });

  const handleMove = (e: React.MouseEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const px = (e.clientX - rect.left) / rect.width - 0.5;
    const py = (e.clientY - rect.top) / rect.height - 0.5;
    setTilt({
      rx: 50 - py * 20,
      rz: -28 + px * 32,
    });
  };

  const handleLeave = () => {
    setTilt({ rx: 52, rz: -28 });
  };

  return (
    <div className="grid items-center gap-12 lg:grid-cols-12 lg:gap-16">
      {/* Left: Interactive 3D Exploded Muslin Stack */}
      <div className="lg:col-span-6">
        <div
          onMouseMove={handleMove}
          onMouseLeave={handleLeave}
          onClick={() => setExploded((v) => !v)}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              setExploded((v) => !v);
            }
          }}
          aria-label="Interactive 3D double-gauze muslin weave model. Move cursor to rotate or click to expand and collapse layers."
          className="relative mx-auto flex h-[340px] w-full max-w-[460px] cursor-grab items-center justify-center rounded-3xl border border-beige bg-gradient-to-br from-ivory via-sage-soft/45 to-beige/55 shadow-soft active:cursor-grabbing sm:h-[400px]"
          style={{ perspective: "1100px" }}
        >
          {/* Ambient soft radial shadow floor */}
          <div
            aria-hidden="true"
            className="absolute bottom-10 h-20 w-56 rounded-full bg-forest/15 blur-2xl transition-transform duration-700"
            style={{ transform: exploded ? "scale(1.08)" : "scale(0.92)" }}
          />

          {/* 3D Rotated Fabric Stack */}
          <div
            className="relative h-48 w-48 transition-transform duration-300 ease-out sm:h-56 sm:w-56"
            style={{
              transformStyle: "preserve-3d",
              transform: `rotateX(${tilt.rx}deg) rotateZ(${tilt.rz}deg)`,
            }}
          >
            {/* Base Layer — Soft Inner Cotton */}
            <div
              className="muslin-weave-pattern absolute inset-0 rounded-2xl border border-white/50 shadow-xl transition-all duration-700 ease-out"
              style={{
                background: selected.base,
                transform: `translateZ(${exploded ? -52 : -8}px)`,
              }}
            >
              <span className="absolute bottom-3 left-3 rounded-full bg-forest/75 px-2.5 py-0.5 font-mono text-[9px] uppercase tracking-widest text-ivory backdrop-blur-sm">
                03 · Inner Gauze
              </span>
            </div>

            {/* Middle Layer — Breathable Air Pocket Matrix */}
            <div
              className="absolute inset-0 rounded-2xl border border-dashed border-forest/35 shadow-lg transition-all duration-700 ease-out"
              style={{
                background: selected.mid,
                opacity: exploded ? 0.92 : 0.78,
                transform: `translateZ(0px)`,
                backgroundImage: `radial-gradient(circle, rgba(31,59,50,0.22) 1.5px, transparent 1.5px)`,
                backgroundSize: "14px 14px",
              }}
            >
              <span className="absolute bottom-3 left-3 rounded-full bg-ivory/90 px-2.5 py-0.5 font-mono text-[9px] uppercase tracking-widest text-forest shadow-sm">
                02 · Micro Air Pocket
              </span>
            </div>

            {/* Top Layer — Pre-Washed Soft Drape */}
            <div
              className="muslin-weave-pattern absolute inset-0 rounded-2xl border border-white/60 shadow-float transition-all duration-700 ease-out"
              style={{
                background: selected.top,
                transform: `translateZ(${exploded ? 56 : 10}px)`,
              }}
            >
              <div className="flex h-full flex-col justify-between p-4">
                <div className="flex items-center justify-between">
                  <span className="rounded-full bg-ivory/85 px-2.5 py-0.5 font-mono text-[9px] uppercase tracking-widest text-forest backdrop-blur-sm">
                    01 · Top Weave
                  </span>
                  <span className="font-mono text-[9px] uppercase tracking-wider text-ivory/90 drop-shadow">
                    2-Ply
                  </span>
                </div>
                <p className="font-serif text-lg italic leading-none text-white drop-shadow-sm">
                  {selected.name}
                </p>
              </div>
            </div>
          </div>

          {/* Interactive Hint Chip */}
          <div className="pointer-events-none absolute bottom-4 right-4 inline-flex items-center gap-1.5 rounded-full border border-forest/15 bg-ivory/90 px-3 py-1 font-mono text-[9px] uppercase tracking-wider text-forest shadow-sm backdrop-blur-sm">
            <Layers className="h-3 w-3 text-sage" />
            {exploded ? "Click to Stack" : "Click to Separate"}
          </div>
          <div className="pointer-events-none absolute left-4 top-4 inline-flex items-center gap-1.5 rounded-full bg-forest px-3 py-1 font-mono text-[9px] uppercase tracking-widest text-ivory shadow-sm">
            <Sparkles className="h-3 w-3 text-clay" />
            Interactive 3D Weave
          </div>
        </div>
      </div>

      {/* Right: Story + Live Swatch Picker */}
      <div className="lg:col-span-6">
        <p className="section-eyebrow">
          <span className="h-px w-6 bg-sage" /> Tactile Craft
        </p>
        <h2 className="section-heading mt-3">
          Move your cursor to <em className="italic text-sage">explore</em> our double-gauze weave.
        </h2>
        <p className="mt-5 text-[15px] leading-relaxed text-ink/80">
          Two whisper-thin open-weave cotton layers are gently bound together during weaving, creating
          microscopic air pockets that breathe effortlessly and grow noticeably softer with every wash.
        </p>

        {/* Botanical Swatch Selector */}
        <div className="mt-7">
          <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-muted">
            Preview Palette — <span className="text-forest">{selected.name}</span>
          </p>
          <div className="mt-3 flex flex-wrap gap-2.5">
            {SWATCHES.map((sw) => {
              const active = sw.id === selected.id;
              return (
                <button
                  key={sw.id}
                  type="button"
                  onClick={() => setSelected(sw)}
                  className={`inline-flex items-center gap-2 rounded-full border px-3.5 py-2 text-xs font-medium transition-all duration-200 ${
                    active
                      ? "border-forest bg-forest text-ivory shadow-card"
                      : "border-beige bg-surface text-ink hover:-translate-y-0.5 hover:border-sage"
                  }`}
                >
                  <span
                    className="h-3.5 w-3.5 rounded-full border border-black/10"
                    style={{ backgroundColor: sw.swatchHex }}
                  />
                  {sw.name}
                </button>
              );
            })}
          </div>
          <p className="mt-3 text-xs text-muted">{selected.note}</p>
        </div>

        {/* Interactive Spec Pills */}
        <div className="mt-7 grid grid-cols-2 gap-3 sm:grid-cols-3">
          <div className="rounded-2xl border border-beige bg-surface p-3.5">
            <Wind className="h-4 w-4 text-sage" strokeWidth={1.6} />
            <p className="mt-2 font-mono text-[10px] uppercase tracking-wider text-muted">Structure</p>
            <p className="mt-0.5 font-serif text-base text-forest">Open 2-Ply</p>
          </div>
          <div className="rounded-2xl border border-beige bg-surface p-3.5">
            <Droplets className="h-4 w-4 text-sage" strokeWidth={1.6} />
            <p className="mt-2 font-mono text-[10px] uppercase tracking-wider text-muted">Softness</p>
            <p className="mt-0.5 font-serif text-base text-forest">Wash-Soft</p>
          </div>
          <div className="col-span-2 rounded-2xl border border-beige bg-surface p-3.5 sm:col-span-1">
            <Layers className="h-4 w-4 text-sage" strokeWidth={1.6} />
            <p className="mt-2 font-mono text-[10px] uppercase tracking-wider text-muted">GSM Spec</p>
            <p className="mt-0.5 font-serif text-base text-forest">Pending Lab</p>
          </div>
        </div>

        <div className="mt-7">
          <button
            type="button"
            onClick={() => setExploded((v) => !v)}
            className="btn-secondary"
          >
            <Layers className="h-3.5 w-3.5" />
            {exploded ? "Collapse Layers" : "Separate Layers in 3D"}
          </button>
        </div>
      </div>
    </div>
  );
}
