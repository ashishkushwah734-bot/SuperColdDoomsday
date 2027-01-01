import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          DEFAULT: "#0F766E",
          dark: "#115E59",
          light: "#CCFBF1",
        },
        surface: {
          paper: "#F8FAFC",
          card: "#FFFFFF",
          muted: "#F1F5F9",
        },
      },
    },
  },
  plugins: [],
};

export default config;
