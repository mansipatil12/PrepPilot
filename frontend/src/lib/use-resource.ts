"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { errorCode, errorMessage } from "@/lib/api/client";
import { useAuthStatus } from "@/lib/auth";
import { DEFAULT_MAX_AGE, fetchCached, isFresh, onInvalidate, peek, setCached, type Result } from "@/lib/query-cache";

export type Resource<T> = {
  data: T | undefined;
  /** Student-facing error message, if the last load failed. */
  error: string | null;
  /** Stable error code from the API envelope (e.g. "no_plan"). */
  errorCode: string | undefined;
  /** True until the first result arrives (cached data counts as arrived). */
  loading: boolean;
  reload: () => Promise<void>;
  setData: (data: T) => void;
};

export type ResourceOptions = {
  /** Cache key shared across components and navigations. Without one, nothing is cached. */
  key?: string;
  /** How long (ms) a cached result is used without refreshing in the background. */
  maxAge?: number;
  /** Refetch while mounted whenever a change elsewhere invalidates the cache. */
  live?: boolean;
  /** Load even when nobody is signed in (public pages such as shared links). */
  public?: boolean;
};

/**
 * Load data from the API once the session is confirmed, with reload support. `load` should be
 * stable or inline. Pass a `key` to share and cache the result (see `query-cache.ts`).
 */
export function useResource<T>(load: () => Promise<Result<T>>, options: ResourceOptions = {}): Resource<T> {
  const { key, maxAge = DEFAULT_MAX_AGE, live = false } = options;
  const status = useAuthStatus();
  // Signed-in pages never ask the API for anything until the session is confirmed, so a
  // signed-out visitor sees only the page skeleton before being sent to /login.
  const ready = options.public || status === "authenticated";

  const loadRef = useRef(load);
  useEffect(() => {
    loadRef.current = load;
  });

  const cached = key ? peek<T>(key) : undefined;
  const [data, setDataState] = useState<T | undefined>(cached?.data);
  const [error, setError] = useState<string | null>(null);
  const [code, setCode] = useState<string | undefined>(undefined);
  const [loading, setLoading] = useState(cached?.data === undefined);
  const mounted = useRef(true);

  const apply = useCallback((res: Result<T>) => {
    if (!mounted.current) return;
    if (res.error) {
      setError(errorMessage(res.error));
      setCode(errorCode(res.error));
    } else {
      setDataState(res.data);
      setError(null);
      setCode(undefined);
    }
    setLoading(false);
  }, []);

  const run = useCallback(
    async (force: boolean) => {
      const res = key ? await fetchCached(key, () => loadRef.current(), { maxAge, force }) : await loadRef.current();
      apply(res);
    },
    [key, maxAge, apply],
  );

  const reload = useCallback(async () => {
    setLoading(true);
    await run(true);
  }, [run]);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  useEffect(() => {
    if (!ready) return;
    // Fresh cached data is shown as is; stale data stays visible while it refreshes.
    if (key && isFresh(key, maxAge)) {
      const hit = peek<T>(key);
      // eslint-disable-next-line react-hooks/set-state-in-effect
      if (hit) apply(hit);
      return;
    }
    void run(false);
  }, [ready, key, maxAge, run, apply]);

  useEffect(() => {
    if (!live || !ready) return;
    return onInvalidate(() => void run(true));
  }, [live, ready, run]);

  const setData = useCallback(
    (next: T) => {
      if (key) setCached(key, next);
      setDataState(next);
    },
    [key],
  );

  return { data, error, errorCode: code, loading, reload, setData };
}
