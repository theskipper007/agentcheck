import { StrictMode, useEffect } from "react";
import { createRoot } from "react-dom/client";
import { HashRouter, Link, Route, Routes, useLocation } from "react-router-dom";
import "./index.css";
import { Shell } from "./components/Shell";
import { EmptyState, Panel } from "./components/ui";
import { useSuites } from "./lib/data";
import { Overview } from "./pages/Overview";
import { RunPage } from "./pages/Run";
import { TracePage } from "./pages/Trace";
import { ComparePage } from "./pages/Compare";

const TITLES: [RegExp, string][] = [
  [/\/compare$/, "Compare"],
  [/\/s\//, "Trace"],
  [/^\/runs\//, "Scenarios"],
];

function RouteEffects() {
  const { pathname } = useLocation();
  useEffect(() => {
    const t = TITLES.find(([re]) => re.test(pathname))?.[1] ?? "Overview";
    document.title = `${t} · AgentCheck`;
    window.scrollTo(0, 0);
  }, [pathname]);
  return null;
}

function App() {
  const suites = useSuites();
  const latest = suites.state === "ready" ? suites.data[0]?.latest.id : undefined;
  return (
    <Shell latestRun={latest}>
      <RouteEffects />
      <Routes>
        <Route path="/" element={<Overview />} />
        <Route path="/runs/:runId" element={<RunPage />} />
        <Route path="/runs/:runId/s/:scenarioId" element={<TracePage />} />
        <Route path="/runs/:runId/compare" element={<ComparePage />} />
        <Route
          path="*"
          element={
            <Panel>
              <EmptyState title="Page not found" body="This address isn't part of the report." action={<Link to="/" className="font-medium text-accent hover:underline underline-offset-4">Back to overview</Link>} />
            </Panel>
          }
        />
      </Routes>
    </Shell>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <HashRouter>
      <App />
    </HashRouter>
  </StrictMode>,
);
