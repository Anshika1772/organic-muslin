import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ivory: "#FAF7F1",
        surface: "#FFFFFF",
        sage: {
          DEFAULT: "#4D6F61",
          soft: "#E5EDE5",
          hover: "#3F5C50",
        },
        forest: "#1F3B32",
        moss: "#2E5246",
        clay: "#C49573",
        beige: "#EBE1D3",
        oat: "#D8CBB8",
        ink: "#222622",
        muted: "#656A61",
      },
      fontFamily: {
        sans: ["var(--font-jakarta)", "system-ui", "sans-serif"],
        serif: ["var(--font-fraunces)", "Georgia", "serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
      letterSpacing: {
        editorial: "0.14em",
      },
      boxShadow: {
        soft: "0 10px 32px -10px rgba(31, 59, 50, 0.12)",
        card: "0 4px 18px -6px rgba(31, 59, 50, 0.08)",
        float: "0 24px 60px -18px rgba(31, 59, 50, 0.22)",
        pill: "0 12px 30px -8px rgba(31, 59, 50, 0.16)",
      },
      animation: {
        "float-slow": "floatSlow 7s ease-in-out infinite",
        "float-reverse": "floatReverse 8.5s ease-in-out infinite",
        marquee: "marqueeScroll 34s linear infinite",
        "pulse-soft": "pulseSoft 4s ease-in-out infinite",
      },
      keyframes: {
        floatSlow: {
          "0%, 100%": { transform: "translate3d(0, 0px, 0) rotateZ(-1.2deg)" },
          "50%": { transform: "translate3d(0, -12px, 18px) rotateZ(1.2deg)" },
        },
        floatReverse: {
          "0%, 100%": { transform: "translate3d(0, 0px, 0) rotateZ(1.4deg)" },
          "50%": { transform: "translate3d(0, 11px, 16px) rotateZ(-1deg)" },
        },
        marqueeScroll: {
          "0%": { transform: "translate3d(0, 0, 0)" },
          "100%": { transform: "translate3d(-50%, 0, 0)" },
        },
        pulseSoft: {
          "0%, 100%": { opacity: "0.55", transform: "scale(1)" },
          "50%": { opacity: "0.9", transform: "scale(1.06)" },
        },
      },
    },
  },
  plugins: [],
};

export default config;
