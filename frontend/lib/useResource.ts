"use client";

import { useCallback, useEffect, useState } from "react";
import { errorMessage } from "@/lib/api";

type Settled<T> = {
  load: () => Promise<T>;
  version: number;
  data: T | undefined;
  error: string | null;
};

export type Resource<T> = {
  data: T | undefined;
  error: string | null;
  loading: boolean;
  reload: () => void;
  setData: (data: T) => void;
};

/**
 * Busca dados ao montar e sempre que `load` mudar (memorize-o com useCallback).
 * Mantém os dados anteriores enquanto recarrega.
 */
export function useResource<T>(load: () => Promise<T>): Resource<T> {
  const [version, setVersion] = useState(0);
  const [settled, setSettled] = useState<Settled<T> | null>(null);

  useEffect(() => {
    let active = true;
    load().then(
      (data) => active && setSettled({ load, version, data, error: null }),
      (error: unknown) =>
        active &&
        setSettled((previous) => ({
          load,
          version,
          data: previous?.data,
          error: errorMessage(error),
        })),
    );
    return () => {
      active = false;
    };
  }, [load, version]);

  const reload = useCallback(() => setVersion((v) => v + 1), []);
  const setData = useCallback(
    (data: T) =>
      setSettled((previous) => ({
        load: previous?.load ?? load,
        version: previous?.version ?? version,
        data,
        error: null,
      })),
    [load, version],
  );

  const loading = settled?.load !== load || settled.version !== version;
  return { data: settled?.data, error: loading ? null : (settled?.error ?? null), loading, reload, setData };
}
