import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      // PULSE Prototype v0.1: Python research engine API (research/pulse_api)
      "/engine": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true
      },
      // Legacy Node API
      "/api": {
        target: "http://localhost:4000",
        changeOrigin: true
      }
    }
  }
});
