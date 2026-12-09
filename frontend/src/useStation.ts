import { useCallback, useEffect, useMemo, useState } from "react";
import { getSnapshot } from "./api";
import { createDemoSnapshot } from "./demo";
import type { StationSnapshot, WorkspaceSource } from "./types";

interface State {
  source: WorkspaceSource;
  snapshot: StationSnapshot | null;
  loading: boolean;
  error: string | null;
  updatedAt: number | null;
}

export function useStation(source: WorkspaceSource, pollMs: number) {
  const [revision, setRevision] = useState(0);
  const demo = useMemo(() => createDemoSnapshot(), []);
  const [state, setState] = useState<State>({
    source,
    snapshot: null,
    loading: true,
    error: null,
    updatedAt: null,
  });
  const refresh = useCallback(() => setRevision((n) => n + 1), []);

  useEffect(() => {
    if (source === "demo") return;
    const controller = new AbortController();
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    setState((previous) =>
      previous.source === source
        ? { ...previous, loading: true, error: null }
        : {
            source,
            snapshot: null,
            loading: true,
            error: null,
            updatedAt: null,
          },
    );

    async function sync() {
      try {
        const snapshot = await getSnapshot(controller.signal);
        if (active)
          setState({
            source,
            snapshot,
            loading: false,
            error: null,
            updatedAt: Date.now(),
          });
      } catch (error) {
        if (active)
          setState((previous) => ({
            ...previous,
            loading: false,
            error:
              error instanceof Error
                ? error.message
                : "Could not reach the local station.",
          }));
      } finally {
        if (active && pollMs > 0) timer = setTimeout(sync, pollMs);
      }
    }
    void sync();
    return () => {
      active = false;
      controller.abort();
      clearTimeout(timer);
    };
  }, [source, revision, pollMs]);

  if (source === "demo")
    return {
      snapshot: demo,
      loading: false,
      error: null,
      updatedAt: null,
      refresh,
    };
  const current =
    state.source === source
      ? state
      : { snapshot: null, loading: true, error: null, updatedAt: null };
  return {
    snapshot: current.snapshot,
    loading: current.loading,
    error: current.error,
    updatedAt: current.updatedAt,
    refresh,
  };
}
