import { lazy, type ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Layout } from "./components/Layout";
import { I18nProvider } from "./i18n";
import { LoginPage } from "./pages/Login";
import { StartPage } from "./pages/Start";
import { AuthProvider, CatalogProvider, useAuth } from "./services/hooks";
import { LiveProvider } from "./services/live";

// Every dashboard page is its own chunk: the first load only needs the shell.
// Layout shows a skeleton (Suspense) while a page chunk loads.
const AgentsPage = lazy(() => import("./pages/Agents").then((m) => ({ default: m.AgentsPage })));
const ChainsPage = lazy(() => import("./pages/Chains").then((m) => ({ default: m.ChainsPage })));
const CockpitPage = lazy(() => import("./pages/Cockpit").then((m) => ({ default: m.CockpitPage })));
const GoalPage = lazy(() => import("./pages/Goal").then((m) => ({ default: m.GoalPage })));
const HelpPage = lazy(() => import("./pages/Help").then((m) => ({ default: m.HelpPage })));
const LogsPage = lazy(() => import("./pages/Logs").then((m) => ({ default: m.LogsPage })));
const OverviewPage = lazy(() => import("./pages/Overview").then((m) => ({ default: m.OverviewPage })));
const ProposalsPage = lazy(() => import("./pages/Proposals").then((m) => ({ default: m.ProposalsPage })));
const ReportPage = lazy(() => import("./pages/Report").then((m) => ({ default: m.ReportPage })));
const SafetyPage = lazy(() => import("./pages/Safety").then((m) => ({ default: m.SafetyPage })));
const SettingsPage = lazy(() => import("./pages/Settings").then((m) => ({ default: m.SettingsPage })));
const TradingPage = lazy(() => import("./pages/Trading").then((m) => ({ default: m.TradingPage })));

function RequireAuth({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  const location = useLocation();
  if (status === "unknown") return null;
  if (status === "out") return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  return <>{children}</>;
}

function Live({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  return <LiveProvider enabled={status === "in"}>{children}</LiveProvider>;
}

export default function App() {
  return (
    <I18nProvider>
      <CatalogProvider>
        <AuthProvider>
          <Live>
            <BrowserRouter>
              <Routes>
                <Route path="/" element={<StartPage />} />
                <Route path="/login" element={<LoginPage />} />
                <Route
                  path="/app"
                  element={
                    <RequireAuth>
                      <Layout />
                    </RequireAuth>
                  }
                >
                  <Route index element={<Navigate to="cockpit" replace />} />
                  <Route path="cockpit" element={<CockpitPage />} />
                  <Route path="overview" element={<OverviewPage />} />
                  <Route path="goal" element={<GoalPage />} />
                  <Route path="chains" element={<ChainsPage />} />
                  <Route path="trading" element={<TradingPage />} />
                  <Route path="agents" element={<AgentsPage />} />
                  <Route path="safety" element={<SafetyPage />} />
                  <Route path="proposals" element={<ProposalsPage />} />
                  <Route path="report" element={<ReportPage />} />
                  <Route path="logs" element={<LogsPage />} />
                  <Route path="settings" element={<SettingsPage />} />
                  <Route path="help" element={<HelpPage />} />
                </Route>
                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </BrowserRouter>
          </Live>
        </AuthProvider>
      </CatalogProvider>
    </I18nProvider>
  );
}
