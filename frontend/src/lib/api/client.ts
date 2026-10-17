import createClient from "openapi-fetch";

import type { components, paths } from "./schema";

/**
 * Typed API client. Types are generated from the backend's OpenAPI schema
 * (`npm run gen:api`), so request/response shapes stay in sync with FastAPI.
 */
export const api = createClient<paths>({
  // Absolute in the browser so `new Request()` never sees a relative URL. API calls only run
  // client-side (in effects/handlers), so the server-render value is never used.
  baseUrl: typeof window === "undefined" ? "/api" : `${window.location.origin}/api`,
  credentials: "same-origin",
  // Resolve fetch per call rather than capturing it at import time (lets tests stub it).
  fetch: (request) => globalThis.fetch(request),
});

export type Schemas = components["schemas"];
export type User = Schemas["UserOut"];

type ErrorEnvelope = { error?: { code?: string; message?: string } };

/** Turn any backend error body into a message safe to show the student. */
export function errorMessage(error: unknown, fallback = "Something went wrong. Please try again."): string {
  const envelope = error as ErrorEnvelope | undefined;
  return envelope?.error?.message ?? fallback;
}

export function errorCode(error: unknown): string | undefined {
  return (error as ErrorEnvelope | undefined)?.error?.code;
}
