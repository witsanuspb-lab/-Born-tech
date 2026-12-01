import type { Config } from "tailwindcss";

// Tokens: see DESIGN.md. Use these names in components, never raw hex values.
export default {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: { DEFAULT: "#0E1113", hover: "#2A2E31" },
        paper: "#F7F6F3",
        surface: "#FFFFFF",
        muted: "#6B675F",
        line: { DEFAULT: "#E2DFD8", strong: "#8A857C" },
        "on-dark": { DEFAULT: "#F2F0EB", muted: "#A3A099" },
        accent: { DEFAULT: "#0F766E", "on-dark": "#5EC9B8", soft: "#E6F2F0" },
        success: "#15803D",
        warning: "#B45309",
        error: "#B42318",
        // admin alias (kept so /admin keeps working)
        brand: { DEFAULT: "#0F766E", dark: "#115E59", light: "#CCFBF1" },
      },
      fontFamily: {
        sans: ['"IBM Plex Sans Thai"', '"Noto Sans Thai"', "Thonburi", '"Leelawadee UI"', "system-ui", "sans-serif"],
        display: ["Anuphan", '"IBM Plex Sans Thai"', "Thonburi", "system-ui", "sans-serif"],
      },
      fontSize: {
        eyebrow: ["13px", { lineHeight: "1.4", letterSpacing: "0.08em" }],
        small: ["15px", { lineHeight: "1.6" }],
        body: ["17px", { lineHeight: "1.7" }],
        lead: ["19px", { lineHeight: "1.7" }],
        h3: ["26px", { lineHeight: "1.3" }],
        stat: ["30px", { lineHeight: "1.2" }],
        "h2-sm": ["32px", { lineHeight: "1.25" }],
        h2: ["44px", { lineHeight: "1.2" }],
        "display-sm": ["40px", { lineHeight: "1.2" }],
        display: ["64px", { lineHeight: "1.15" }],
      },
      maxWidth: { content: "1200px", form: "640px", measure: "65ch" },
      borderRadius: { sm: "4px" },
    },
  },
  plugins: [],
} satisfies Config;
