import type { Config } from "tailwindcss";

export default {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: { sans: ["\"Noto Sans Thai\"", "Sarabun", "Thonburi", "\"Leelawadee UI\"", "system-ui", "sans-serif"] },
      colors: { brand: { DEFAULT: "#0f766e", dark: "#115e59", light: "#ccfbf1" } },
    },
  },
  plugins: [],
} satisfies Config;
