import { useEffect, useState } from "react";
import type { CompareDetail, RunDetail, ScenarioDetail, SuiteSummary } from "./types";

// The report reads static JSON written by `agentcheck export`, so it can be
// hosted anywhere. `agentcheck serve` serves the same files.
const BASE = `${import.meta.env.BASE_URL}data`;

export type Load<T> = { state: "loading" } | { state: "error"; message: string } | { state: "ready"; data: T };

const cache = new Map<string, Promise<unknown>>();

function getJSON<T>(path: string): Promise<T> {
  if (!cache.has(path)) {
    const p = fetch(`${BASE}/${path}`).then(async (r) => {
      if (r.status === 404) throw new Error("not-found");
      if (!r.ok) throw new Error(`The server answered ${r.status}.`);
      return r.json();
    });
    p.catch(() => cache.delete(path));
    cache.set(path, p);
  }
  return cache.get(path) as Promise<T>;
}

function useJSON<T>(path: string | null): Load<T> {
  const [load, setLoad] = useState<Load<T>>({ state: "loading" });
  useEffect(() => {
    if (!path) return;
    let live = true;
    setLoad({ state: "loading" });
    getJSON<T>(path).then(
      (data) => live && setLoad({ state: "ready", data }),
      (e: Error) => live && setLoad({ state: "error", message: e.message }),
    );
    return () => {
      live = false;
    };
  }, [path]);
  return load;
}

const safe = (s: string) => encodeURIComponent(s);

export const useSuites = () => useJSON<SuiteSummary[]>("suites.json");
export const useRun = (id: string) => useJSON<RunDetail>(`runs/${safe(id)}.json`);
export const useScenario = (run: string, sid: string) => useJSON<ScenarioDetail>(`runs/${safe(run)}/${safe(sid)}.json`);
export const useCompare = (id: string) => useJSON<CompareDetail>(`compare/${safe(id)}.json`);
