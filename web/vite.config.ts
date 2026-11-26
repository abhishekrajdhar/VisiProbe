import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Dev: the API runs separately (`visiprobe web` or `python -m visiprobe.api`) on 8787 and is proxied.
// Build: `npm run build` writes web/dist, which the API server serves at http://127.0.0.1:8787.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { port: 5173, proxy: { "/api": "http://127.0.0.1:8787" } },
  // pre-bundle everything up front: a mid-session re-optimisation can serve two React copies to the browser
  optimizeDeps: {
    include: ["react", "react-dom", "react-dom/client", "react-router-dom", "three", "@react-three/fiber", "@react-three/drei",
      "@react-three/postprocessing", "postprocessing", "framer-motion", "recharts", "zustand", "three/addons/utils/BufferGeometryUtils.js"],
  },
  resolve: { dedupe: ["react", "react-dom", "three"] },
  build: {
    outDir: "dist",
    chunkSizeWarningLimit: 1600,
    rollupOptions: {
      output: {
        // vendor chunks: the 3D stack is only fetched by pages that render a scene
        manualChunks(id: string) {
          if (!id.includes("node_modules")) return undefined;
          if (/node_modules\/three\//.test(id)) return "three";
          if (/@react-three|postprocessing|three-stdlib|camera-controls|troika|maath|meshline/.test(id)) return "r3f";
          if (/recharts|d3-|victory-vendor/.test(id)) return "charts";
          return undefined;
        },
      },
    },
  },
});
