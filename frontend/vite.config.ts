import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { viteStaticCopy } from "vite-plugin-static-copy";

export default defineConfig({
  envDir: "..",
  plugins: [
    react(),
    viteStaticCopy({
      targets: [
        { src: "node_modules/cesium/Build/Cesium/Workers", dest: "cesium" },
        { src: "node_modules/cesium/Build/Cesium/Assets", dest: "cesium" },
        { src: "node_modules/cesium/Build/Cesium/Widgets", dest: "cesium" },
        { src: "node_modules/cesium/Build/Cesium/ThirdParty", dest: "cesium" },
        { src: "node_modules/maplibre-gl/dist/maplibre-gl-worker.mjs", dest: "assets" }
      ],
      watch: { options: { ignored: ["**/desktop.ini"] } }
    })
  ],
  define: {
    CESIUM_BASE_URL: JSON.stringify("/cesium")
  },
  optimizeDeps: {
    exclude: ["maplibre-gl"]
  },
  server: {
    port: 5175,
    strictPort: true,
    proxy: {
      "/api": "http://127.0.0.1:8010"
    }
  }
});
