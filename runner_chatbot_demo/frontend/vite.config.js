import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // Forward /api calls to the FastAPI backend (app.py), so the browser sees one
    // origin and no CORS setup is needed.
    proxy: {
      "/api": "http://127.0.0.1:8080",
    },
  },
});
