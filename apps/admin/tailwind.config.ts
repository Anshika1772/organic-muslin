import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#F8F6F2",
        panel: "#FFFFFF",
        sidebar: "#162B24",
        sidebarHover: "#213B32",
        primary: {
          DEFAULT: "#1F3B32",
          light: "#E5EDE5",
          hover: "#2E5246",
        },
        accent: "#4D6F61",
        clay: "#C49573",
        borderLight: "#E6DFD4",
        ink: "#222622",
        muted: "#656A61",
      },
      fontFamily: {
        sans: ["var(--font-jakarta)", "system-ui", "sans-serif"],
        serif: ["var(--font-fraunces)", "Georgia", "serif"],
      },
    },
  },
  plugins: [],
};

export default config;
