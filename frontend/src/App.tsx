import type { ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Layout } from "./components/Layout";
import { I18nProvider } from "./i18n";
import { AgentsPage } from "./pages/Agents";
import { ChainsPage } from "./pages/Chains";
import { CockpitPage } from "./pages/Cockpit";
import { GoalPage } from "./pages/Goal";
import { HelpPage } from "./pages/Help";
import { LoginPage } from "./pages/Login";
import { LogsPage } from "./pages/Logs";
import { OverviewPage } from "./pages/Overview";
import { ProposalsPage } from "./pages/Proposals";
import { ReportPage } from "./pages/Report";
import { SafetyPage } from "./pages/Safety";
import { SettingsPage } from "./pages/Settings";
import { StartPage } from "./pages/Start";
import { TradingPage } from "./pages/Trading";
import { AuthProvider, CatalogProvider, useAuth } from "./services/hooks";
import { LiveProvider } from "./services/live";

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
