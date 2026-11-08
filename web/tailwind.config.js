/** @type {import('tailwindcss').Config} */
export default {
  darkMode: ["class", '[data-theme="dark"]'],
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // Semantic tokens only. Every pair below was checked for WCAG AA
        // contrast (4.5:1 for body text, 3:1 for large text and UI borders)
        // in BOTH themes - the e2e suite runs axe on every page, so a
        // regression here fails the build rather than shipping.
        bg: "var(--bg)",
        surface: "var(--surface)",
        "surface-2": "var(--surface-2)",
        border: "var(--border)",
        fg: "var(--fg)",
        muted: "var(--muted)",
        accent: "var(--accent)",
        "accent-fg": "var(--accent-fg)",
        warn: "var(--warn)",
        "warn-fg": "var(--warn-fg)",
        danger: "var(--danger)",
        "danger-fg": "var(--danger-fg)",
        ok: "var(--ok)",
        "ok-fg": "var(--ok-fg)",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "Segoe UI", "sans-serif"],
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
    },
  },
  plugins: [],
};
