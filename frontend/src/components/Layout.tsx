import { Suspense, useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useI18n } from "../i18n";
import { eurText } from "../services/format";
import { useApi, useAuth } from "../services/hooks";
import { useLive } from "../services/live";
import type { PublicInfo } from "../services/types";
import { NavIcon, type NavKey } from "./icons";
import { Disclaimer, LanguageSwitch, Logo, Skeleton } from "./ui";

const NAV: readonly NavKey[] = ["cockpit", "overview", "goal", "chains", "trading", "agents", "safety", "proposals", "report", "logs", "settings", "help"];

export const APP_VERSION = typeof __APP_VERSION__ === "string" ? __APP_VERSION__ : "dev";

export function Footer() {
  const { t } = useI18n();
  return (
    <footer className="mt-10 space-y-3 border-t border-line pt-4 pb-6">
      <Disclaimer compact />
      <p className="text-center text-xs text-muted">
        Y NOT AI TRADING {APP_VERSION} · {t("app.poweredBy")}
      </p>
    </footer>
  );
}

/** Header badge with the real start capital of this test run (v1.2: set per user). */
export function CapitalBadge() {
  const { t, lang } = useI18n();
  const { data } = useApi<PublicInfo>("/api/public/info", { refreshMs: 600_000 });
  if (!data) return null;
  return (
    <span className="inline-flex items-center rounded-full border border-accent/40 bg-accent/10 px-2 py-0.5 text-xs font-semibold text-accent" title={t("profile.badgeTitle")}>
      {t("profile.badge", { capital: eurText(data.start_capital_eur, lang) })}
    </span>
  );
}

export function Layout() {
  const { t } = useI18n();
  const { logout } = useAuth();
  const { connected } = useLive();
  const [open, setOpen] = useState(false);

  const links = (
    <nav className="flex flex-col gap-1" aria-label="Navigation">
      {NAV.map((key) => (
        <NavLink
          key={key}
          to={`/app/${key}`}
          onClick={() => setOpen(false)}
          className={({ isActive }) =>
            `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
              isActive ? "bg-accent/15 text-text" : "text-muted hover:bg-surface2 hover:text-text"
            }`
          }
        >
          <NavIcon name={key} className="h-5 w-5 shrink-0 text-accent" />
          {t(`nav.${key}`)}
        </NavLink>
      ))}
    </nav>
  );

  const liveBadge = (
    <span className="inline-flex items-center gap-1.5 text-xs text-muted" role="status">
      <span className={`h-2 w-2 rounded-full ${connected ? "bg-success" : "bg-amber animate-pulse"}`} aria-hidden="true" />
      {connected ? t("app.live") : t("app.offline")}
    </span>
  );

  return (
    <div className="bg-grid min-h-dvh">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-xl focus:bg-accent-fill focus:px-4 focus:py-2 focus:text-white"
      >
        {t("app.skip")}
      </a>
      {/* Mobile top bar */}
      <header className="sticky top-0 z-40 flex items-center justify-between border-b border-line bg-bg/90 px-4 py-3 backdrop-blur lg:hidden">
        <Logo size={30} />
        <div className="flex items-center gap-3">
          <span className="hidden sm:inline-flex">
            <CapitalBadge />
          </span>
          {liveBadge}
          <button
            type="button"
            className="rounded-xl border border-line px-3 py-2 text-sm"
            onClick={() => setOpen((v) => !v)}
            aria-expanded={open}
            aria-controls="mobile-nav"
          >
            {t("app.menu")}
          </button>
        </div>
      </header>
      {open && (
        <div id="mobile-nav" className="fixed inset-x-0 top-[57px] z-30 max-h-[calc(100dvh-57px)] overflow-y-auto border-b border-line bg-surface p-3 lg:hidden">
          {links}
          <div className="mt-3 flex items-center justify-between px-3">
            <LanguageSwitch />
            <button className="text-sm text-muted hover:text-text" onClick={() => void logout()}>
              {t("app.logout")}
            </button>
          </div>
        </div>
      )}

      <div className="mx-auto flex max-w-[1500px]">
        <aside className="sticky top-0 hidden h-dvh w-60 shrink-0 flex-col gap-6 border-r border-line p-4 lg:flex">
          <div>
            <Logo size={34} />
            <div className="mt-1 text-[11px] tracking-[0.2em] text-muted">AI TRADING</div>
          </div>
          <div className="flex-1 overflow-y-auto">{links}</div>
          <div className="space-y-3">
            <CapitalBadge />
            {liveBadge}
            <div className="flex items-center justify-between">
              <LanguageSwitch />
              <button className="text-sm text-muted hover:text-text" onClick={() => void logout()}>
                {t("app.logout")}
              </button>
            </div>
          </div>
        </aside>
        <main id="main" tabIndex={-1} className="min-w-0 flex-1 p-4 outline-none sm:p-6 lg:p-8">
          <Suspense fallback={<Skeleton lines={6} className="max-w-3xl" />}>
            <Outlet />
          </Suspense>
          <Footer />
        </main>
      </div>
    </div>
  );
}
