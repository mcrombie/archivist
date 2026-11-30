/**
 * Plain language: Configure the frontend development server so the React interface can reach
 * the local Python API while you work.
 *
 * Technical role: Enable the Vite React plugin, serve development on port 5173, and proxy /api
 * requests to 127.0.0.1:8000. This proxy is development configuration, not evidence of deployed
 * routing.
 */

import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:8000"
    }
  }
});
