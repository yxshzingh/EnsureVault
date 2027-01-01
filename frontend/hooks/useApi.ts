import { useCallback, useEffect, useState } from "react";
import { api, errorText } from "@/lib/api";

/** Load data from the API. `reload` refreshes it without clearing what's on screen. */
export function useApi<T>(path: string) {
  const [state, setState] = useState<{ path: string; data?: T; error?: string }>({ path: "" });
  const [turn, setTurn] = useState(0);

  useEffect(() => {
    let current = true;
    api<T>(path)
      .then((data) => current && setState({ path, data }))
      .catch((e) => current && setState({ path, error: errorText(e) }));
    return () => {
      current = false; // an older, slower answer must not replace a newer one
    };
  }, [path, turn]);

  const reload = useCallback(() => setTurn((n) => n + 1), []);
  const fresh = state.path === path;
  return { data: fresh ? state.data : undefined, error: fresh ? state.error : undefined, loading: !fresh, reload };
}
