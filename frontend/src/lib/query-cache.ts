/**
 * A tiny client-side cache for GET requests, shared by every `useResource` with a `key`.
 *
 * - **Deduplication:** two components asking for the same key share one request.
 * - **Across navigations:** a page you've seen shows its last data instantly, then refreshes
 *   in the background once the entry is older than its `maxAge` (stale-while-revalidate).
 * - **Invalidation:** any successful change (POST/PUT/PATCH/DELETE through the API client, see
 *   `api/client.ts`) drops every entry, so no page shows data from before your action. Mounted
 *   resources marked `live` refetch straight away; the rest load fresh on their next mount.
 * - **Privacy:** signing in, out, or as someone else clears everything (see `auth.tsx`).
 *
 * We use this instead of a library like TanStack Query because the app only needs these four
 * behaviours and already funnels every read through `useResource`.
 */

export type Result<T> = { data?: T; error?: unknown };

type Entry = {
  result?: Result<unknown>;
  fetchedAt: number;
  promise?: Promise<Result<unknown>>;
};

const entries = new Map<string, Entry>();
const invalidationListeners = new Set<() => void>();
// Bumped by every invalidation, so a request that started before it can't store old data.
let generation = 0;

/** Default age (ms) after which a cached entry is refreshed in the background. */
export const DEFAULT_MAX_AGE = 15_000;

export function peek<T>(key: string): Result<T> | undefined {
  return entries.get(key)?.result as Result<T> | undefined;
}

export function isFresh(key: string, maxAge = DEFAULT_MAX_AGE): boolean {
  const entry = entries.get(key);
  return !!entry?.result && !entry.result.error && Date.now() - entry.fetchedAt < maxAge;
}

/**
 * Load `key`, sharing an in-flight request and reusing a fresh result. `force` always starts a
 * new request (but still shares one that's already in flight).
 */
export function fetchCached<T>(
  key: string,
  load: () => Promise<Result<T>>,
  { maxAge = DEFAULT_MAX_AGE, force = false }: { maxAge?: number; force?: boolean } = {},
): Promise<Result<T>> {
  const entry = entries.get(key);
  if (entry?.promise) return entry.promise as Promise<Result<T>>;
  if (!force && isFresh(key, maxAge)) return Promise.resolve(entry!.result as Result<T>);

  const startedIn = generation;
  const promise = load().then(
    (result) => {
      const current = entries.get(key);
      if (generation === startedIn) {
        // Errors aren't kept as cached results: the next mount should try again.
        if (result.error) entries.delete(key);
        else entries.set(key, { result, fetchedAt: Date.now() });
      } else if (current?.promise === promise) {
        entries.delete(key);
      }
      return result;
    },
    (error: unknown) => {
      if (entries.get(key)?.promise === promise) entries.delete(key);
      throw error;
    },
  );
  entries.set(key, { ...entry, fetchedAt: entry?.fetchedAt ?? 0, promise });
  return promise;
}

/** Warm the cache for a page you're likely to open next. Errors are ignored. */
export function prefetch<T>(key: string, load: () => Promise<Result<T>>, maxAge = DEFAULT_MAX_AGE): void {
  fetchCached(key, load, { maxAge }).catch(() => undefined);
}

/** Replace a cached value after an optimistic or confirmed local update. */
export function setCached<T>(key: string, data: T): void {
  entries.set(key, { result: { data }, fetchedAt: Date.now() });
}

/** Drop every cached entry and tell mounted `live` resources to refetch. */
export function invalidateAll(): void {
  generation++;
  entries.clear();
  for (const listener of [...invalidationListeners]) listener();
}

/** Drop everything without notifying anyone (sign-out, user switch, tests). */
export function clearQueryCache(): void {
  generation++;
  entries.clear();
}

export function onInvalidate(listener: () => void): () => void {
  invalidationListeners.add(listener);
  return () => invalidationListeners.delete(listener);
}
