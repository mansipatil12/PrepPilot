import createClient from "openapi-fetch";

import { invalidateAll } from "@/lib/query-cache";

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

// POSTs that only read: they never make cached data out of date.
const READ_ONLY_POSTS = new Set(["/notes/ask"]);

const unauthorizedListeners = new Set<() => void>();

/** Called when any request comes back 401 (expired or revoked session). */
export function onUnauthorized(listener: () => void): () => void {
  unauthorizedListeners.add(listener);
  return () => unauthorizedListeners.delete(listener);
}

api.use({
  async onResponse({ request, response, schemaPath }) {
    if (response.status === 401 && schemaPath !== "/auth/login") {
      for (const listener of [...unauthorizedListeners]) listener();
      return;
    }
    if (request.method === "GET" || !response.ok || READ_ONLY_POSTS.has(schemaPath)) return;
    if (schemaPath === "/study-plans/sync") {
      // Opening the app syncs the plan; only a sync that actually changed something counts.
      const body = (await response.clone().json().catch(() => null)) as { adapted?: unknown; backlog?: unknown } | null;
      if (!body?.adapted && !body?.backlog) return;
    }
    invalidateAll();
  },
});

/** For uploads sent with plain `fetch` (multipart): keep the cache honest afterwards. */
export function afterMutation(response: Response): void {
  if (response.ok) invalidateAll();
}

export type Schemas = components["schemas"];
export type User = Schemas["UserOut"];

// API field names whose form label reads differently.
const FIELD_LABELS: Record<string, string> = { display_name: "name" };

type ValidationDetail = { loc?: (string | number)[]; msg?: string };
type ErrorEnvelope = { error?: { code?: string; message?: string; details?: unknown } };

/**
 * A rejected form field, in words: "Check the email: value is not a valid email address."
 * The backend's generic "Request validation failed" would mean nothing to a student.
 */
function validationMessage(details: unknown): string {
  const first = Array.isArray(details) ? (details[0] as ValidationDetail | undefined) : undefined;
  const field = first?.loc?.filter((part) => typeof part === "string" && part !== "body").at(-1);
  const reason = first?.msg?.replace(/^Value error, /, "");
  if (typeof field !== "string" || !reason) return "Some of the details aren't valid. Check the form and try again.";
  const what = FIELD_LABELS[field] ?? field.replace(/_/g, " ");
  return `Check the ${what}: ${reason.charAt(0).toLowerCase()}${reason.slice(1).replace(/\.?$/, ".")}`;
}

/** Turn any backend error body into a message safe to show the student. */
export function errorMessage(error: unknown, fallback = "Something went wrong. Please try again."): string {
  const envelope = error as ErrorEnvelope | undefined;
  if (envelope?.error?.code === "validation_error") return validationMessage(envelope.error.details);
  return envelope?.error?.message ?? fallback;
}

export function errorCode(error: unknown): string | undefined {
  return (error as ErrorEnvelope | undefined)?.error?.code;
}
