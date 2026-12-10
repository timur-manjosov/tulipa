/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vite";
// The version comes from the repository's VERSION file; package.json mirrors it and a
// backend test (tests/test_version.py) fails if the two ever differ.
import pkg from "./package.json";

/** Adds <link rel="preload"> for the three Sora woff2 files so text renders in Sora at once. */
function preloadFonts(): Plugin {
  return {
    name: "tulipa-preload-fonts",
    apply: "build",
    transformIndexHtml: {
      order: "post",
      handler(_html, ctx) {
        const fonts = Object.keys(ctx.bundle ?? {}).filter((f) => /sora-latin-(400|600|700)-normal.*\.woff2$/.test(f));
        return fonts.map((file) => ({
          tag: "link",
          attrs: { rel: "preload", href: `/${file}`, as: "font", type: "font/woff2", crossorigin: "" },
          injectTo: "head",
        }));
      },
    },
  };
}

export default defineConfig({
  plugins: [react(), tailwindcss(), preloadFonts()],
  define: { __APP_VERSION__: JSON.stringify(pkg.version) },
  server: {
    // Local development: the backend runs on :8000
    proxy: { "/api": { target: "http://127.0.0.1:8000", ws: true } },
  },
  build: {
    outDir: "dist",
    sourcemap: false,
    // Pages are lazy chunks. The largest chunk is "charts" (~426 kB raw), loaded only
    // when a curve is drawn; anything bigger than that should be looked at.
    chunkSizeWarningLimit: 450,
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [
            // Framework: own long-cached chunk, needed on every page.
            { name: "react", test: /node_modules[\\/](react|react-dom|scheduler|react-router|react-router-dom|cookie|set-cookie-parser)[\\/]/, priority: 20 },
            // Everything else from node_modules is recharts and its helpers (d3, redux, …):
            // only loaded where a curve is drawn.
            { name: "charts", test: /node_modules[\\/]/, priority: 10 },
          ],
        },
      },
    },
  },
  test: { environment: "jsdom", globals: false },
});
