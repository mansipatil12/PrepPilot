"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { errorCode, errorMessage } from "@/lib/api/client";

type Result<T> = { data?: T; error?: unknown };

export type Resource<T> = {
  data: T | undefined;
  /** Student-facing error message, if the last load failed. */
  error: string | null;
  /** Stable error code from the API envelope (e.g. "no_plan"). */
  errorCode: string | undefined;
  loading: boolean;
  reload: () => Promise<void>;
  setData: (data: T) => void;
};

/** Load data from the API on mount, with reload support. `load` should be stable or inline. */
export function useResource<T>(load: () => Promise<Result<T>>): Resource<T> {
  const loadRef = useRef(load);
  useEffect(() => {
    loadRef.current = load;
  });
  const [data, setData] = useState<T | undefined>(undefined);
  const [error, setError] = useState<string | null>(null);
  const [code, setCode] = useState<string | undefined>(undefined);
  const [loading, setLoading] = useState(true);

  const reload = useCallback(async () => {
    setLoading(true);
    const res = await loadRef.current();
    if (res.error) {
      setError(errorMessage(res.error));
      setCode(errorCode(res.error));
    } else {
      setData(res.data);
      setError(null);
      setCode(undefined);
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void reload();
  }, [reload]);

  return { data, error, errorCode: code, loading, reload, setData };
}
