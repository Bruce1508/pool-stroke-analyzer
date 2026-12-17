import { defineConfig } from "vitest/config";
import vue from "@vitejs/plugin-vue";
import { VitePWA } from "vite-plugin-pwa";

export default defineConfig({
  plugins: [
    vue(),
    VitePWA({
      registerType: "autoUpdate",
      includeAssets: ["icon.svg"],
      manifest: {
        name: "strokelab drills",
        short_name: "strokelab",
        description: "Open pool drills, scored on your phone. Works offline.",
        theme_color: "#0f5132",
        background_color: "#ffffff",
        display: "standalone",
        start_url: "/",
        icons: [{ src: "icon.svg", sizes: "any", type: "image/svg+xml", purpose: "any" }],
      },
      workbox: {
        globPatterns: ["**/*.{js,css,html,svg,webmanifest}"],
        navigateFallback: "/index.html",
      },
    }),
  ],
  server: { fs: { allow: [".."] } }, // the bundled drills live in ../drills
  test: { include: ["src/**/*.test.ts", "scripts/**/*.test.ts"] },
});
