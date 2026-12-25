import { useEffect, useState } from "react";

export type Health = {
  ok: boolean;
  mock?: boolean;
  models?: ("local" | "cloud")[]; // the ones that are set up; missing while an older API is still running
  embeddings: boolean;
  local_available: boolean;
};

/** Poll /api/health every 30s. `null` means unknown (not loaded yet, or the request failed). */
export function useHealth() {
  const [health, setHealth] = useState<Health | null>(null);
  useEffect(() => {
    const load = () =>
      fetch("/api/health")
        .then((r) => (r.ok ? r.json() : null))
        .then(setHealth)
        .catch(() => setHealth(null));
    load();
    const t = setInterval(load, 30_000);
    return () => clearInterval(t);
  }, []);
  return health;
}
