import { vi } from "vitest";

type Handler = unknown | ((url: URL, init?: RequestInit) => Response | Promise<Response>);

/** A JSON reply like the API sends. */
export function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

/**
 * Replace the global fetch with a small router for tests.
 * Keys are "METHOD /path" or just "/path" (any method). A value is the JSON to send back,
 * or a function that builds the Response. Unknown paths get a 404.
 * Call vi.unstubAllGlobals() after each test.
 */
export function mockFetch(routes: Record<string, Handler>) {
  const spy = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const href = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    const url = new URL(href, "http://localhost");
    const method = (init?.method ?? "GET").toUpperCase();
    const handler = routes[`${method} ${url.pathname}`] ?? routes[url.pathname];
    if (handler === undefined) return jsonResponse({ detail: "Not found." }, 404);
    if (typeof handler === "function") return handler(url, init);
    return jsonResponse(handler);
  });
  vi.stubGlobal("fetch", spy);
  return spy;
}
