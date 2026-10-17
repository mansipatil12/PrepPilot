import { vi } from "vitest";

type Route = {
  method?: string;
  path: string;
  /** A value, or a function evaluated per request (body is evaluated before status). */
  body?: unknown;
  status?: number | (() => number);
};

/**
 * Stub `fetch` with canned API responses. Paths are matched against the request URL
 * (e.g. "/api/auth/me"). Unmatched requests fail the test loudly.
 */
export function mockApi(routes: Route[]) {
  const calls: { method: string; path: string; body: unknown }[] = [];
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const request = input instanceof Request ? input : new Request(input, init);
    const path = new URL(request.url, "http://localhost").pathname;
    const text = await request.clone().text();
    calls.push({ method: request.method, path, body: text ? JSON.parse(text) : undefined });
    const route = routes.find((r) => r.path === path && (r.method ?? "GET") === request.method);
    if (!route) throw new Error(`Unmocked request: ${request.method} ${path}`);
    const body = typeof route.body === "function" ? route.body() : route.body;
    const status = (typeof route.status === "function" ? route.status() : route.status) ?? 200;
    return new Response(status === 204 ? null : JSON.stringify(body ?? {}), {
      status,
      headers: { "Content-Type": "application/json" },
    });
  });
  vi.stubGlobal("fetch", fetchMock);
  return { calls, fetchMock };
}
