import { defineConfig } from "vitest/config";
import vue from "@vitejs/plugin-vue";
import { VitePWA } from "vite-plugin-pwa";

export default defineConfig({
  plugins: [
    vue(),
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
      workbox: { globPatterns: ["**/*.{js,css,html,png,svg}"] },
    }),
  ],
  // Dev server may read web/, the bundled drills and the schemas only; ".." would expose data/, keypoints and evidence.
  server: { fs: { allow: [".", "../drills", "../schemas"] } },
  test: { include: ["src/**/*.test.ts", "scripts/**/*.test.ts"] },
});
