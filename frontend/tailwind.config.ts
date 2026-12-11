import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}", "../tests/frontend/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          900: "var(--color-brand-900)",
          600: "var(--color-brand-600)",
          100: "var(--color-brand-100)",
        },
        accent: { 500: "var(--color-accent-500)" },
        bg: "var(--color-bg)",
        surface: "var(--color-surface)",
        border: "var(--color-border)",
        text: { DEFAULT: "var(--color-text)", muted: "var(--color-text-muted)" },
        success: "var(--color-success)",
        warning: "var(--color-warning)",
        danger: "var(--color-danger)",
        seat: {
          available: "var(--seat-available)",
          locked: "var(--seat-locked)",
          mine: "var(--seat-mine)",
          booked: "var(--seat-booked)",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
      },
      fontSize: {
        xs: "12px",
        sm: "14px",
        base: "16px",
        lg: "20px",
        xl: "24px",
        "2xl": "32px",
      },
    },
  },
  plugins: [],
} satisfies Config;
