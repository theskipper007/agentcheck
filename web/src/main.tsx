import { StrictMode, useEffect } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Link, Outlet, Route, Routes, useLocation } from "react-router-dom";
import "./index.css";
import { Shell } from "./components/Shell";
import { EmptyState, Panel } from "./components/ui";
import { useSuites } from "./lib/data";
import { Overview } from "./pages/Overview";
import { RunPage } from "./pages/Run";
import { TracePage } from "./pages/Trace";
import { ComparePage } from "./pages/Compare";
import { Landing } from "./pages/Landing";

const TITLES: [RegExp, string][] = [
  [/\/compare$/, "Compare"],
  [/\/s\//, "Trace"],
  [/^\/demo\/runs\//, "Scenarios"],
];

function RouteEffects() {
  const { pathname } = useLocation();
  useEffect(() => {
    if (pathname.startsWith("/demo")) {
      const t = TITLES.find(([re]) => re.test(pathname))?.[1] ?? "Overview";
      document.title = `${t} · AgentCheck demo`;
    }
    window.scrollTo(0, 0);
  }, [pathname]);
  return null;
}

function Report() {
  const suites = useSuites();
  const latest = suites.state === "ready" ? suites.data[0]?.latest.id : undefined;
  return (
    <Shell latestRun={latest}>
      <Outlet />
    </Shell>
  );
}

function NotFound() {
  return (
    <Panel>
      <EmptyState title="Page not found" body="This address isn't part of AgentCheck." action={<Link to="/" className="font-medium text-accent-ink hover:underline underline-offset-4">Go to the home page</Link>} />
    </Panel>
  );
}

function App() {
  return (
    <>
      <RouteEffects />
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/demo" element={<Report />}>
          <Route index element={<Overview />} />
          <Route path="runs/:runId" element={<RunPage />} />
          <Route path="runs/:runId/s/:scenarioId" element={<TracePage />} />
          <Route path="runs/:runId/compare" element={<ComparePage />} />
          <Route path="*" element={<NotFound />} />
        </Route>
        <Route path="*" element={<Shell><NotFound /></Shell>} />
      </Routes>
    </>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </StrictMode>,
);
