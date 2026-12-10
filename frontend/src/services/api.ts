/** Small fetch wrapper: same-origin cookies, CSRF header on changes, typed errors. */

export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: string,
    /** Structured detail (v1.2 profile API: {code, key, message, findings}). */
    public body: unknown = null,
  ) {
    super(`HTTP ${status}: ${detail}`);
  }
}

let csrfToken = "";
let onUnauthorized: (() => void) | null = null;

export function setCsrf(token: string): void {
  csrfToken = token;
}

export function setUnauthorizedHandler(fn: (() => void) | null): void {
  onUnauthorized = fn;
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (method !== "GET") headers["X-CSRF-Token"] = csrfToken;
  const response = await fetch(path, {
    method,
    headers,
    credentials: "same-origin",
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    let detail = response.statusText;
    let body: unknown = null;
    try {
      const data = (await response.json()) as { detail?: unknown };
      if (typeof data.detail === "string") detail = data.detail;
      else if (data.detail && typeof data.detail === "object") body = data.detail;
    } catch {
      // not JSON
    }
    if (response.status === 401 && onUnauthorized && !path.startsWith("/api/auth/login")) {
      onUnauthorized();
    }
    throw new ApiError(response.status, detail, body);
  }
  return (await response.json()) as T;
}

// Identical GET requests that are already on their way share one network request
// (several components asking for the same path at the same moment).
const inflight = new Map<string, Promise<unknown>>();

function getOnce<T>(path: string): Promise<T> {
  const running = inflight.get(path);
  if (running) return running as Promise<T>;
  const promise = request<T>("GET", path).finally(() => inflight.delete(path));
  inflight.set(path, promise);
  return promise;
}

export const api = {
  get: <T>(path: string) => getOnce<T>(path),
  post: <T>(path: string, body?: unknown) => request<T>("POST", path, body ?? {}),
  put: <T>(path: string, body?: unknown) => request<T>("PUT", path, body ?? {}),
};
