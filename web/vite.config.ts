import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // The dev server proxies /api to the backend so that the browser makes
    // same-origin requests in development. Without this, every dev request is
    // cross-origin and depends on the CORS allowlist being right - which
    // turns a frontend change into a backend config change.
    proxy: {
      "/api": { target: "http://localhost:8000", changeOrigin: true },
      "/healthz": { target: "http://localhost:8000", changeOrigin: true },
      "/readyz": { target: "http://localhost:8000", changeOrigin: true },
    },
  },
  build: {
    outDir: "dist",
    sourcemap: true,
    rollupOptions: {
      output: {
        // Recharts plus its d3 dependencies are most of the bundle and are
        // used by two of six pages. Splitting them means the Ask page - the
        // one a reader hits first - does not download a charting library to
        // render text.
        manualChunks: {
          react: ["react", "react-dom", "react-router-dom"],
          charts: ["recharts"],
          markdown: ["react-markdown"],
          query: ["@tanstack/react-query"],
        },
      },
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    globals: true,
    css: false,
    exclude: ["**/node_modules/**", "**/e2e/**"],
  },
});
