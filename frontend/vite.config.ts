import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// `vite build --mode demo` makes a self-contained static demo (no server):
// relative asset paths and the recorded trips from demo-data/ copied in.
export default defineConfig(({ mode }) => ({
  plugins: [react()],
  base: mode === "demo" ? "./" : "/",
  publicDir: mode === "demo" ? "demo-data" : "public",
  build: { outDir: mode === "demo" ? "dist-demo" : "dist" },
  server: {
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
}));
