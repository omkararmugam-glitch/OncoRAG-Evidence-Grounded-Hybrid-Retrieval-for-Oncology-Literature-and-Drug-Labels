import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import { useEffect, useState } from "react";
import {
  Activity,
  BarChart3,
  BookOpen,
  LifeBuoy,
  Database,
  Gauge,
  GitCompare,
  MessageSquare,
  Moon,
  Route as RouteIcon,
  Sun,
} from "lucide-react";
import { cn } from "./lib/cn";
import { SafetyBanner, SafetyFooter } from "./components/SafetyNotice";
import { ReadinessPill } from "./components/ReadinessPill";
import { TokenDialog } from "./components/TokenDialog";
import AskPage from "./pages/AskPage";
import ComparePage from "./pages/ComparePage";
import TracePage from "./pages/TracePage";
import CorpusPage from "./pages/CorpusPage";
import EvaluationPage from "./pages/EvaluationPage";
import OperationsPage from "./pages/OperationsPage";
import ReferencePage from "./pages/ReferencePage";
import UsagePage from "./pages/UsagePage";
import ResultsPage from "./pages/ResultsPage";
import { HelpProvider } from "./reference/HelpPanel";
import { TermProvider } from "./explain/TermPanel";

const NAV = [
  { to: "/ask", label: "Ask", icon: MessageSquare },
  { to: "/compare", label: "Compare", icon: GitCompare },
  { to: "/trace", label: "Evidence trace", icon: RouteIcon },
  { to: "/corpus", label: "Corpus", icon: Database },
  { to: "/evaluation", label: "Evaluation", icon: BookOpen },
  { to: "/results", label: "Results", icon: BarChart3 },
  { to: "/operations", label: "Operations", icon: Activity },
  { to: "/usage", label: "Usage", icon: Gauge },
  { to: "/reference", label: "Reference", icon: LifeBuoy },
];

function useTheme() {
  const [theme, setTheme] = useState<"light" | "dark">(() => {
    try {
      const stored = localStorage.getItem("clinicalrag.theme");
      if (stored === "light" || stored === "dark") return stored;
    } catch {
      /* private browsing can throw; fall through to the system preference */
    }
    return window.matchMedia?.("(prefers-color-scheme: dark)").matches
      ? "dark"
      : "light";
  });

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    try {
      localStorage.setItem("clinicalrag.theme", theme);
    } catch {
      /* a per-viewer convenience; not worth failing over */
    }
  }, [theme]);

  return { theme, setTheme };
}

export default function App() {
  const { theme, setTheme } = useTheme();

  return (
    <HelpProvider>
      <TermProvider>
    <div className="min-h-screen flex flex-col bg-bg text-fg">
      {/* Keyboard users land here first and can jump past the nav. */}
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-3 focus:top-3 focus:z-50 focus:rounded focus:bg-accent focus:px-3 focus:py-2 focus:text-accent-fg"
      >
        Skip to main content
      </a>

      {/*
        The safety banner is rendered ABOVE the header and cannot be dismissed
        permanently - it is re-rendered on every page load by construction,
        because it is part of the layout rather than a component with
        dismissed-state in storage.
      */}
      <SafetyBanner />

      <header className="sticky top-0 z-30 border-b border-border bg-surface/95 backdrop-blur">
        <div className="mx-auto max-w-7xl px-4">
          <div className="flex h-14 items-center justify-between gap-4">
            <div className="flex items-center gap-3 min-w-0">
              <span className="font-semibold tracking-tight whitespace-nowrap">
                ClinicalRAG{" "}
                <span className="text-muted font-normal">Console</span>
              </span>
              <ReadinessPill />
            </div>
            <div className="flex items-center gap-2">
              <TokenDialog />
              <button
                type="button"
                onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
                className="rounded-md border border-border p-2 hover:bg-surface-2"
                aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
              >
                {theme === "dark" ? (
                  <Sun className="h-4 w-4" aria-hidden="true" />
                ) : (
                  <Moon className="h-4 w-4" aria-hidden="true" />
                )}
              </button>
            </div>
          </div>

          <nav aria-label="Main" className="-mb-px flex gap-1 overflow-x-auto">
            {NAV.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) =>
                  cn(
                    "flex items-center gap-2 whitespace-nowrap border-b-2 px-3 py-2 text-sm",
                    isActive
                      ? "border-accent text-accent font-medium"
                      : "border-transparent text-muted hover:text-fg hover:border-border",
                  )
                }
              >
                <Icon className="h-4 w-4" aria-hidden="true" />
                {label}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>

      <main id="main" className="mx-auto w-full max-w-7xl flex-1 px-4 py-6">
        <Routes>
          <Route path="/" element={<Navigate to="/ask" replace />} />
          <Route path="/ask" element={<AskPage />} />
          <Route path="/compare" element={<ComparePage />} />
          <Route path="/trace" element={<TracePage />} />
          <Route path="/corpus" element={<CorpusPage />} />
          <Route path="/corpus/:documentId" element={<CorpusPage />} />
          <Route path="/evaluation" element={<EvaluationPage />} />
          <Route path="/evaluation/:runId" element={<EvaluationPage />} />
          <Route path="/operations" element={<OperationsPage />} />
          <Route path="/usage" element={<UsagePage />} />
          <Route path="/results" element={<ResultsPage />} />
          {/* The depth is a query parameter, not a path segment, so a
              topic link keeps working when the reader switches depth. */}
          <Route path="/reference" element={<ReferencePage />} />
          <Route path="/reference/:topic" element={<ReferencePage />} />
          <Route
            path="*"
            element={
              <div className="rounded-lg border border-border bg-surface p-6">
                <h1 className="text-lg font-semibold">Page not found</h1>
                <p className="mt-2 text-sm text-muted">
                  That route does not exist in this console.
                </p>
              </div>
            }
          />
        </Routes>
      </main>

      <SafetyFooter />
    </div>
      </TermProvider>
    </HelpProvider>
  );
}
