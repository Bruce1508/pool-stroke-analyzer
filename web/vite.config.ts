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
        icons: [{ src: "icon.svg", sizes: "any", type: "image/svg+xml" }],
      },
      workbox: { globPatterns: ["**/*.{js,css,html}"] },
    }),
  ],
  // Dev server may read web/ and the bundled drills only; ".." would expose data/, keypoints and evidence.
  server: { fs: { allow: [".", "../drills"] } },
  test: { include: ["src/**/*.test.ts", "scripts/**/*.test.ts"] },
});
