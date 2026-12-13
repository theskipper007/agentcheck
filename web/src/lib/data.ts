import { useEffect, useState } from "react";
import type { CompareDetail, RunDetail, ScenarioDetail, SuiteSummary } from "./types";

// By default the report reads static JSON written by `agentcheck export`, so it
// can be hosted anywhere. Built with VITE_DATA_SOURCE=api, it reads the same
// payloads from the live API instead (the Vercel deploy does this).
const FROM_API = import.meta.env.VITE_DATA_SOURCE === "api";
const BASE = FROM_API ? "/api" : `${import.meta.env.BASE_URL}data`;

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

const paths = FROM_API
  ? {
      suites: () => "suites",
      run: (id: string) => `runs/${safe(id)}`,
      scenario: (run: string, sid: string) => `runs/${safe(run)}/scenarios/${safe(sid)}`,
      compare: (id: string) => `compare?head=${safe(id)}`,
    }
  : {
      suites: () => "suites.json",
      run: (id: string) => `runs/${safe(id)}.json`,
      scenario: (run: string, sid: string) => `runs/${safe(run)}/${safe(sid)}.json`,
      compare: (id: string) => `compare/${safe(id)}.json`,
    };

export const useSuites = () => useJSON<SuiteSummary[]>(paths.suites());
export const useRun = (id: string) => useJSON<RunDetail>(paths.run(id));
export const useScenario = (run: string, sid: string) => useJSON<ScenarioDetail>(paths.scenario(run, sid));
export const useCompare = (id: string) => useJSON<CompareDetail>(paths.compare(id));
