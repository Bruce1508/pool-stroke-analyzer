import { defineConfig } from "vitest/config";
import vue from "@vitejs/plugin-vue";
import { VitePWA } from "vite-plugin-pwa";
import { readFileSync } from "node:fs";
import { exportValidator } from "./scripts/export-validator.ts";

/** The headers Vercel sends (vercel.json), also sent by `vite preview`, so the browser tests run under the deployed CSP. */
const vercel = JSON.parse(readFileSync(new URL("./vercel.json", import.meta.url), "utf8")) as { headers: { source: string; headers: { key: string; value: string }[] }[] };
const previewHeaders = Object.fromEntries(vercel.headers.find((h) => h.source === "/(.*)")!.headers.map((h) => [h.key, h.value]));

export default defineConfig({
  plugins: [
    vue(),
    exportValidator(),
    VitePWA({
      registerType: "autoUpdate",
      manifest: {
        name: "strokelab drills",
        short_name: "strokelab",
        description: "Open pool drills, scored on your phone. Works offline.",
        theme_color: "#0f5132",
        icons: [
          { src: "icon.svg", sizes: "any", type: "image/svg+xml" },
          { src: "icon-192.png", sizes: "192x192", type: "image/png" },
          { src: "icon-512.png", sizes: "512x512", type: "image/png" },
          { src: "icon-maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
        ],
      },
      workbox: { globPatterns: ["**/*.{js,css,html,png,svg,woff2}"] },
    }),
  ],
  // Dev server may read web/, the bundled drills and the schemas only; ".." would expose data/, keypoints and evidence.
  server: { fs: { allow: [".", "../drills", "../schemas"] } },
  preview: { headers: previewHeaders },
  test: { include: ["src/**/*.test.ts", "scripts/**/*.test.ts"] },
});
