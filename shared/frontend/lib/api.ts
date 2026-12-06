import { SESSION_EXPIRED_EVENT, tokens, type TokenPair } from "./tokens";

export const API_URL = (import.meta.env.VITE_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

interface RequestOptions extends Omit<RequestInit, "body"> {
  /** Sent as JSON. */
  json?: unknown;
  /** Sent as-is (for example FormData for file uploads). */
  body?: BodyInit;
  /** Attach the access token. Default true. */
  auth?: boolean;
}

let refreshing: Promise<boolean> | null = null;

/**
 * Get a new token pair. Many requests may fail at once, so they share one refresh call.
 * Each refresh token works once (ADR 0018): the new pair replaces the old one in storage.
 */
function refreshTokens(): Promise<boolean> {
  const refreshToken = tokens.refresh();
  if (!refreshToken) return Promise.resolve(false);
  refreshing ??= fetch(`${API_URL}/api/v1/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refreshToken }),
  })
    .then(async (res) => {
      if (res.ok) {
        tokens.save((await res.json()) as TokenPair);
        return true;
      }
      // Another tab may have used the same refresh token a moment earlier and saved a new
      // pair. Then the refusal is expected and the new tokens can be used.
      const current = tokens.refresh();
      return current !== null && current !== refreshToken;
    })
    .catch(() => false)
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

function send(path: string, options: RequestOptions): Promise<Response> {
  const { json, body, auth = true, headers, ...rest } = options;
  const finalHeaders = new Headers(headers);
  if (json !== undefined) finalHeaders.set("Content-Type", "application/json");
  const access = tokens.access();
  if (auth && access) finalHeaders.set("Authorization", `Bearer ${access}`);
  return fetch(`${API_URL}${path}`, {
    ...rest,
    headers: finalHeaders,
    body: json !== undefined ? JSON.stringify(json) : body,
  });
}

async function errorMessage(res: Response): Promise<string> {
  try {
    const data = await res.json();
    if (typeof data.detail === "string") return data.detail;
    if (Array.isArray(data.detail) && data.detail[0]?.msg) return data.detail[0].msg;
  } catch {
    // The body was not JSON.
  }
  return `Request failed (${res.status}).`;
}

/** Call the API. On 401 it refreshes the access token once and retries. */
export async function apiResponse(path: string, options: RequestOptions = {}): Promise<Response> {
  let res: Response;
  try {
    res = await send(path, options);
  } catch {
    throw new ApiError(0, "Cannot reach the server. Is the backend running?");
  }

  if (res.status === 401 && options.auth !== false && tokens.refresh()) {
    if (await refreshTokens()) {
      res = await send(path, options);
    } else {
      tokens.clear();
      window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
    }
  }

  if (!res.ok) throw new ApiError(res.status, await errorMessage(res));
  return res;
}

/** Call the API and read the JSON reply. */
export async function api<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const res = await apiResponse(path, options);
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}
