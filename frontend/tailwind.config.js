/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "-apple-system", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      colors: {
        navy: {
          950: "#050b18",
          900: "#0a1228",
          850: "#0f1936",
          800: "#162244",
          700: "#1e2e57",
        },
        brand: {
          50: "#eff6ff",
          100: "#dbeafe",
          200: "#bfdbfe",
          300: "#93c5fd",
          400: "#60a5fa",
          500: "#3b82f6",
          600: "#2563eb",
          700: "#1d4ed8",
          800: "#1e40af",
          900: "#1e3a8a",
          950: "#172554",
        },
        accent: {
          purple: "#8b5cf6",
          cyan: "#06b6d4",
        },
        risk: {
          low: "#10b981",
          medium: "#f59e0b",
          high: "#f97316",
          critical: "#ef4444",
        },
      },
      boxShadow: {
        card: "0 1px 2px 0 rgba(5, 11, 24, 0.08), 0 4px 12px -2px rgba(5, 11, 24, 0.06)",
        glow: "0 0 24px -4px rgba(59, 130, 246, 0.35)",
      },
    },
  },
  plugins: [],
};
