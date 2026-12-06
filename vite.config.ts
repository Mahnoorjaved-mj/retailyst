/// <reference types="vitest/config" />
import { fileURLToPath, URL } from "node:url";

import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const fromRoot = (path: string) => fileURLToPath(new URL(path, import.meta.url));

// One frontend for the whole repo. The Vite root is core/frontend; each app's
// screens live in <app>/frontend (assortment, stock, pricing, assistant) and are reached through the aliases below.
export default defineConfig({
  root: fromRoot("./core/frontend"),
  envDir: fromRoot("."), // read VITE_* values from the root .env
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      "@core": fromRoot("./core/frontend"),
      "@shared": fromRoot("./shared/frontend"),
      "@assortment": fromRoot("./assortment/frontend"),
      "@stock": fromRoot("./stock/frontend"),
      "@pricing": fromRoot("./pricing/frontend"),
      "@assistant": fromRoot("./assistant/frontend"),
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
    include: ["{core,shared,assortment,stock,pricing,assistant}/**/*.test.{ts,tsx}"],
    environment: "jsdom",
    setupFiles: [fromRoot("./shared/frontend/test/setup.ts")],
  },
});
