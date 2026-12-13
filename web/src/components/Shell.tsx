import { useEffect, useState, type ReactNode } from "react";
import { Link, NavLink } from "react-router-dom";

export function useTheme() {
  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme ?? "light");
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);
  // Follow the system setting until the reader picks a theme themselves.
  useEffect(() => {
    const mq = matchMedia("(prefers-color-scheme: dark)");
    const follow = () => {
      let chosen: string | null = null;
      try {
        chosen = localStorage.getItem("ac-theme");
      } catch {
        /* storage blocked */
      }
      if (!chosen) setTheme(mq.matches ? "dark" : "light");
    };
    follow();
    mq.addEventListener("change", follow);
    return () => mq.removeEventListener("change", follow);
  }, []);
  const toggle = () =>
    setTheme((t) => {
      const next = t === "dark" ? "light" : "dark";
      try {
        localStorage.setItem("ac-theme", next);
      } catch {
        /* private mode: the choice lasts for this page only */
      }
      return next;
    });
  return [theme, toggle] as const;
}

export function Mark() {
  return (
    <svg width="20" height="20" viewBox="0 0 32 32" aria-hidden>
      <rect width="32" height="32" rx="7" className="fill-ink" />
      <path d="M9 16.5l4.5 4.5L23 11.5" fill="none" stroke="var(--accent)" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function Shell({ children, latestRun }: { children: ReactNode; latestRun?: string }) {
  const [theme, toggle] = useTheme();
  const nav = "relative flex h-14 items-center px-2 text-sm font-medium text-ink-2 hover:text-ink sm:px-3";
  const active = "text-ink after:absolute after:inset-x-2 after:bottom-0 after:h-0.5 after:rounded-full after:bg-ink sm:after:inset-x-3";
  return (
    <div className="flex min-h-screen flex-col">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-panel focus:px-3 focus:py-2">
        Skip to results
      </a>
      <header className="border-b border-line bg-panel px-4 sm:px-6 lg:px-8">
        <div className="wrap mx-auto flex h-14 max-w-[1216px] items-center gap-0.5 sm:gap-2">
          <Link to="/" aria-label="AgentCheck home" className="mr-1 -ml-1.5 flex h-11 min-w-11 items-center gap-2 rounded-md px-1.5 font-semibold hover:bg-sunken hover:text-accent-ink max-[359px]:hidden sm:mr-4">
            <Mark />
            <span className="hidden sm:inline">AgentCheck</span>
          </Link>
          <nav aria-label="Main" className="flex items-center gap-1">
            <NavLink to="/demo" end className={({ isActive }) => `${nav} ${isActive ? active : ""}`}>
              Overview
            </NavLink>
            {latestRun && (
              <>
                <NavLink to={`/demo/runs/${latestRun}`} end className={({ isActive }) => `${nav} ${isActive ? active : ""}`}>
                  Scenarios
                </NavLink>
                <NavLink to={`/demo/runs/${latestRun}/compare`} className={({ isActive }) => `${nav} ${isActive ? active : ""}`}>
                  Compare
                </NavLink>
              </>
            )}
          </nav>
          <button
            type="button"
            onClick={toggle}
            aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
            className="ml-auto flex h-11 w-11 shrink-0 items-center justify-end rounded-md text-ink-2 hover:text-ink"
          >
            {theme === "dark" ? (
              <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden>
                <circle cx="8" cy="8" r="3.2" fill="none" stroke="currentColor" strokeWidth="1.5" />
                <path d="M8 1v2M8 13v2M1 8h2M13 8h2M3 3l1.4 1.4M11.6 11.6 13 13M3 13l1.4-1.4M11.6 4.4 13 3" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
              </svg>
            ) : (
              <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden>
                <path d="M13.5 9.6A5.8 5.8 0 0 1 6.4 2.5a5.8 5.8 0 1 0 7.1 7.1Z" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" />
              </svg>
            )}
          </button>
        </div>
      </header>
      <main id="main" tabIndex={-1} className="min-h-svh flex-1 px-4 py-8 outline-none sm:px-6 lg:px-8">
        <div className="wrap mx-auto max-w-[1216px]">{children}</div>
      </main>
      <footer className="border-t border-line px-4 sm:px-6 lg:px-8">
        <div className="wrap mx-auto flex max-w-[1216px] flex-wrap items-center justify-between gap-2 py-6 text-xs text-ink-3">
          <span>AgentCheck 1.0 · test and eval harness for tool-using agents</span>
          <span>Report built from stored runs. Nothing on this page calls a model.</span>
        </div>
      </footer>
    </div>
  );
}
