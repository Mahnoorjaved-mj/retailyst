/// <reference types="vitest/config" />
import { fileURLToPath, URL } from "node:url";

import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const fromRoot = (path: string) => fileURLToPath(new URL(path, import.meta.url));

// One frontend for the whole repo. The Vite root is core/frontend; each app's
// screens live in <app>_app/frontend (assortment_app, stock_app, ...) and are reached through the aliases below.
export default defineConfig({
  root: fromRoot("./core/frontend"),
  envDir: fromRoot("."), // read VITE_* values from the root .env
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      "@core": fromRoot("./core/frontend"),
      "@shared": fromRoot("./shared/frontend"),
      "@assortment": fromRoot("./assortment_app/frontend"),
      "@stock": fromRoot("./stock_app/frontend"),
      "@pricing": fromRoot("./pricing_app/frontend"),
      "@assistant": fromRoot("./assistant_app/frontend"),
    },
  },
  server: {
    port: 5173,
    fs: { allow: [fromRoot(".")] },
  },
  build: {
    outDir: fromRoot("./core/frontend/dist"),
    emptyOutDir: true,
  },
  test: {
    root: fromRoot("."),
    include: [
      "{core,shared,assortment_app,stock_app,pricing_app,assistant_app}/**/*.test.{ts,tsx}",
    ],
    environment: "jsdom",
    setupFiles: [fromRoot("./shared/frontend/test/setup.ts")],
  },
});
