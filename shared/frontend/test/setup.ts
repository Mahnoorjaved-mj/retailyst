import "@testing-library/jest-dom/vitest";
import { cleanup, configure } from "@testing-library/react";
import { afterEach } from "vitest";

// findBy... and waitFor wait up to 4 s (default 1 s): on a busy PC the first render of a
// page can take longer than 1 s. Stays under Vitest's 5 s limit per test.
configure({ asyncUtilTimeout: 4000 });

afterEach(() => {
  cleanup();
  localStorage.clear();
});
