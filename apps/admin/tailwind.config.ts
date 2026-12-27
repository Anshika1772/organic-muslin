import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#F6F7F5",
        panel: "#FFFFFF",
        sidebar: "#1C2B26",
        sidebarHover: "#263A33",
        primary: {
          DEFAULT: "#29483E",
          light: "#E8EEE7",
          hover: "#1F3730",
        },
        accent: "#547568",
        borderLight: "#E5E7E3",
        ink: "#1F2421",
        muted: "#646B66",
      },
      fontFamily: {
        sans: ["var(--font-inter)", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};

export default config;
