import { Suspense, useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { useI18n } from "../i18n";
import { eurText } from "../services/format";
import { useApi, useAuth } from "../services/hooks";
import { useLive } from "../services/live";
import type { LightColor, PublicInfo, SourcesResponse } from "../services/types";
import { Icon, NavIcon, type IconName, type NavKey } from "./icons";
import { Disclaimer, LanguageSwitch, Logo, Skeleton, ThemeSwitch, ToastProvider } from "./ui";

/** Sidebar groups (v1.3). "overview" is the second level of the cockpit (Live | Kennzahlen). */
export const NAV_GROUPS: readonly { key: "overview" | "run" | "system" | "help"; items: readonly NavKey[] }[] = [
  { key: "overview", items: ["cockpit", "trading", "chains"] },
  { key: "run", items: ["goal", "report", "proposals", "settings"] },
  { key: "system", items: ["agents", "safety", "logs"] },
  { key: "help", items: ["help"] },
];
/** Phone bottom bar; everything else is in the "Mehr" sheet. */
export const MOBILE_NAV: readonly NavKey[] = ["cockpit", "trading", "goal", "safety"];

export const APP_VERSION = typeof __APP_VERSION__ === "string" ? __APP_VERSION__ : "dev";
const COLLAPSE_KEY = "tulipa.nav";

/** Which navigation entry a path belongs to (/app/overview is part of the cockpit). */
export function navKeyFor(pathname: string): NavKey | null {
  const segment = pathname.split("/")[2] ?? "";
  if (segment === "overview") return "cockpit";
  for (const group of NAV_GROUPS) if ((group.items as readonly string[]).includes(segment)) return segment as NavKey;
  return null;
}

export function Footer() {
  const { t } = useI18n();
  return (
    <footer className="mt-12 space-y-2 pt-4 pb-6">
      <Disclaimer compact />
      <p className="text-2xs text-muted">
        Y NOT AI TRADING {APP_VERSION} · {t("app.poweredBy")}
      </p>
    </footer>
  );
}

/** Badge with the real start capital of this test run (v1.2: set per user). */
export function CapitalBadge() {
  const { t, lang } = useI18n();
  const { data } = useApi<PublicInfo>("/api/public/info", { refreshMs: 600_000 });
  if (!data) return null;
  return (
    <span className="tabular inline-flex items-center rounded-full bg-accent-container px-2.5 py-0.5 text-xs font-semibold text-on-accent-container" title={t("profile.badgeTitle")}>
      {t("profile.badge", { capital: eurText(data.start_capital_eur, lang) })}
    </span>
  );
}

const CHIP: Record<LightColor, { tone: string; icon: IconName }> = {
  green: { tone: "bg-gain-container text-on-gain-container", icon: "check" },
  yellow: { tone: "bg-warn-container text-on-warn-container ring-2 ring-warn", icon: "warning" },
  red: { tone: "bg-loss-container text-on-loss-container ring-2 ring-loss", icon: "alert" },
  blue: { tone: "bg-info-container text-on-info-container", icon: "clock" },
};

/** System status as a chip in the header. A click opens the safety page (Not-Aus). */
export function StatusChip({ compact = false }: { compact?: boolean }) {
  const { t, pick } = useI18n();
  const { data } = useApi<SourcesResponse>("/api/sources", { refreshMs: 15_000, events: ["warning", "risk"] });
  if (!data) return <span className="inline-block h-8 w-28 rounded-full bg-surface2" aria-hidden="true" />;
  const { color, reason } = data.system;
  const chip = CHIP[color];
  const label = `${t("status.title")}: ${t(`status.${color}`)} – ${pick(reason)}. ${t("status.chipHint")}`;
  return (
    <Link
      to="/app/safety"
      aria-label={label}
      title={pick(reason)}
      className={`hit-44 inline-flex min-h-8 items-center gap-1.5 rounded-full px-3 text-xs font-semibold whitespace-nowrap transition-[filter] hover:brightness-[1.04] ${chip.tone}`}
    >
      <Icon name={chip.icon} className="h-4 w-4 shrink-0" strokeWidth={2.2} />
      <span aria-hidden="true">{compact ? t(`status.chipShort.${color}`) : t(`status.chip.${color}`)}</span>
    </Link>
  );
}

function LiveDot() {
  const { t } = useI18n();
  const { connected } = useLive();
  return (
    <span className="inline-flex items-center gap-1.5 text-xs text-muted" role="status">
      <span className={`h-2 w-2 rounded-full ${connected ? "bg-gain" : "bg-warn motion-safe:animate-pulse"}`} aria-hidden="true" />
      {connected ? t("app.live") : t("app.offline")}
    </span>
  );
}

function AccountMenu() {
  const { t } = useI18n();
  const { logout } = useAuth();
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => box.current && !box.current.contains(e.target as Node) && setOpen(false);
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("click", close);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("click", close);
      document.removeEventListener("keydown", esc);
    };
  }, [open]);
  return (
    <div ref={box} className="relative">
      <button
        type="button"
        aria-expanded={open}
        aria-haspopup="true"
        aria-label={t("app.account")}
        onClick={() => setOpen((v) => !v)}
        className="hit-44 inline-flex h-9 w-9 items-center justify-center rounded-full bg-surface2 text-muted transition-colors hover:text-text"
      >
        <Icon name="user" className="h-5 w-5" />
      </button>
      {open && (
        <div className="fade-enter absolute top-11 right-0 z-40 w-56 rounded-md bg-surface3 p-2 shadow-3">
          <div className="space-y-2 px-2 py-1.5">
            <CapitalBadge />
            <LiveDot />
          </div>
          <button
            type="button"
            onClick={() => void logout()}
            className="mt-1 flex min-h-11 w-full items-center gap-2 rounded-sm px-2 text-sm font-medium text-text hover:bg-surface2"
          >
            <Icon name="logout" className="h-5 w-5 text-muted" />
            {t("app.logout")}
          </button>
        </div>
      )}
    </div>
  );
}

function NavItem({ item, collapsed, onNavigate }: { item: NavKey; collapsed: boolean; onNavigate?: () => void }) {
  const { t } = useI18n();
  const { pathname } = useLocation();
  const active = navKeyFor(pathname) === item;
  return (
    <Link
      to={`/app/${item}`}
      onClick={onNavigate}
      aria-current={active ? "page" : undefined}
      title={collapsed ? t(`nav.${item}`) : undefined}
      className={`group relative flex min-h-11 items-center gap-3 rounded-full px-3 text-sm font-medium transition-colors duration-150 ${
        active ? "bg-accent-container text-on-accent-container" : "text-muted hover:bg-surface2 hover:text-text"
      } ${collapsed ? "justify-center px-0" : ""}`}
    >
      <NavIcon name={item} className="h-5 w-5 shrink-0" />
      <span className={collapsed ? "sr-only" : "truncate"}>{t(`nav.${item}`)}</span>
    </Link>
  );
}

function NavGroups({ collapsed = false, onNavigate, exclude = [] }: { collapsed?: boolean; onNavigate?: () => void; exclude?: readonly NavKey[] }) {
  const { t } = useI18n();
  return (
    <div className="flex flex-col gap-5">
      {NAV_GROUPS.map((group) => {
        const items = group.items.filter((i) => !exclude.includes(i));
        if (items.length === 0) return null;
        const labelled = group.key !== "help";
        return (
          <div key={group.key} role="group" aria-label={labelled ? t(`nav.groups.${group.key}`) : undefined}>
            {labelled &&
              (collapsed ? (
                <div className="mx-auto mb-2 h-px w-6 bg-line" aria-hidden="true" />
              ) : (
                <div className="mb-1.5 px-3 text-2xs font-semibold text-muted" aria-hidden="true">
                  {t(`nav.groups.${group.key}`)}
                </div>
              ))}
            <ul className="flex flex-col gap-0.5">
              {items.map((item) => (
                <li key={item}>
                  <NavItem item={item} collapsed={collapsed} onNavigate={onNavigate} />
                </li>
              ))}
            </ul>
          </div>
        );
      })}
    </div>
  );
}

function readCollapsed(): boolean {
  try {
    return localStorage.getItem(COLLAPSE_KEY) === "collapsed";
  } catch {
    return false;
  }
}

/** Phone "Mehr" sheet: all other sections plus appearance, language and logout. */
function MoreSheet({ onClose }: { onClose: () => void }) {
  const { t } = useI18n();
  const { logout } = useAuth();
  const panel = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const trigger = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    panel.current?.querySelector<HTMLElement>("button, a")?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key !== "Tab" || !panel.current) return;
      const items = Array.from(panel.current.querySelectorAll<HTMLElement>("button, a"));
      const first = items[0];
      const last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last?.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first?.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      trigger?.focus();
    };
  }, [onClose]);
  return (
    <div className="fade-enter fixed inset-0 z-50 bg-black/40 lg:hidden" onClick={onClose}>
      <div
        ref={panel}
        role="dialog"
        aria-modal="true"
        aria-label={t("nav.moreTitle")}
        onClick={(e) => e.stopPropagation()}
        className="sheet-enter pb-safe absolute inset-x-0 bottom-0 max-h-[85dvh] overflow-y-auto rounded-t-xl bg-surface p-4 shadow-3"
      >
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-title font-semibold">{t("nav.moreTitle")}</h2>
          <button type="button" onClick={onClose} aria-label={t("nav.close")} className="inline-flex h-11 w-11 items-center justify-center rounded-full bg-surface2 text-muted">
            <Icon name="close" className="h-5 w-5" />
          </button>
        </div>
        <NavGroups onNavigate={onClose} exclude={MOBILE_NAV} />
        <div className="mt-5 flex flex-wrap items-center gap-3 border-t border-line pt-4">
          <ThemeSwitch />
          <LanguageSwitch />
          <CapitalBadge />
          <LiveDot />
        </div>
        <button type="button" onClick={() => void logout()} className="mt-4 flex min-h-11 w-full items-center gap-2 rounded-full px-3 text-sm font-medium text-text hover:bg-surface2">
          <Icon name="logout" className="h-5 w-5 text-muted" />
          {t("app.logout")}
        </button>
      </div>
    </div>
  );
}

/** "Live | Kennzahlen": the cockpit and its second level (the former overview page). */
export function CockpitViews() {
  const { t } = useI18n();
  const link = ({ isActive }: { isActive: boolean }) =>
    `hit-44 inline-flex min-h-8 items-center rounded-full px-3.5 text-xs font-semibold transition-colors ${isActive ? "bg-primary text-on-primary" : "text-muted hover:text-text"}`;
  return (
    <nav aria-label={t("nav.view")} className="inline-flex rounded-full bg-surface2 p-1">
      <NavLink to="/app/cockpit" className={link}>
        {t("nav.live")}
      </NavLink>
      <NavLink to="/app/overview" className={link}>
        {t("nav.metrics")}
      </NavLink>
    </nav>
  );
}

export function Layout() {
  const { t } = useI18n();
  const { pathname } = useLocation();
  const [collapsed, setCollapsed] = useState(readCollapsed);
  const [more, setMore] = useState(false);
  const current = navKeyFor(pathname);
  const group = NAV_GROUPS.find((g) => current && g.items.includes(current));

  const toggle = () => {
    setCollapsed((v) => {
      try {
        localStorage.setItem(COLLAPSE_KEY, v ? "expanded" : "collapsed");
      } catch {
        // not remembered – fine
      }
      return !v;
    });
  };

  useEffect(() => setMore(false), [pathname]);

  return (
    <ToastProvider>
      <div className="bg-mesh min-h-dvh">
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-full focus:bg-primary focus:px-4 focus:py-2 focus:text-on-primary"
        >
          {t("app.skip")}
        </a>

        <div className="flex">
          {/* Desktop sidebar */}
          <aside
            className={`sticky top-0 hidden h-dvh shrink-0 flex-col gap-6 overflow-y-auto py-5 transition-[width] duration-200 lg:flex ${collapsed ? "w-[76px] px-3" : "w-[248px] px-4"}`}
          >
            <Link to="/app/cockpit" className={`flex items-center ${collapsed ? "justify-center" : "px-2"}`} aria-label="Y NOT – Cockpit">
              <Logo size={32} withText={!collapsed} />
            </Link>
            <nav aria-label={t("nav.main")} className="flex-1">
              <NavGroups collapsed={collapsed} />
            </nav>
            <div className={`flex flex-col gap-3 ${collapsed ? "items-center" : "px-2"}`}>
              {!collapsed && <LiveDot />}
              <button
                type="button"
                onClick={toggle}
                aria-label={collapsed ? t("nav.expand") : t("nav.collapse")}
                title={collapsed ? t("nav.expand") : t("nav.collapse")}
                className="inline-flex h-11 w-11 items-center justify-center rounded-full text-muted transition-colors hover:bg-surface2 hover:text-text"
              >
                <Icon name={collapsed ? "chevronRight" : "chevronLeft"} className="h-5 w-5" />
              </button>
            </div>
          </aside>

          <div className="flex min-w-0 flex-1 flex-col">
            {/* Header: desktop shows section › page; phone shows logo. Both carry the status chip. */}
            <header
              data-app-header
              className="sticky top-0 z-30 flex min-h-16 items-center justify-between gap-3 bg-bg/80 px-4 backdrop-blur-md sm:px-6 lg:px-8"
              style={{ paddingTop: "env(safe-area-inset-top)" }}
            >
              <div className="flex min-w-0 items-center gap-2">
                <Link to="/app/cockpit" className="lg:hidden" aria-label="Y NOT – Cockpit">
                  <Logo size={30} withText={false} />
                </Link>
                <p className="hidden min-w-0 truncate text-sm text-muted lg:block">
                  {group && group.key !== "help" && <span>{t(`nav.groups.${group.key}`)} › </span>}
                  {current && <span className="font-semibold text-text">{t(`nav.${current}`)}</span>}
                </p>
              </div>
              <div className="flex items-center gap-2 sm:gap-3">
                <span className="lg:hidden">
                  <StatusChip compact />
                </span>
                <span className="hidden lg:inline-flex">
                  <StatusChip />
                </span>
                <span className="hidden lg:inline-flex">
                  <ThemeSwitch />
                </span>
                <span className="hidden lg:inline-flex">
                  <LanguageSwitch />
                </span>
                <span className="hidden lg:inline-flex">
                  <AccountMenu />
                </span>
              </div>
            </header>

            <main id="main" tabIndex={-1} className="mx-auto w-full max-w-[1320px] min-w-0 flex-1 px-4 pt-2 pb-28 outline-none sm:px-6 lg:px-8 lg:pb-8">
              <Suspense fallback={<Skeleton lines={6} className="max-w-3xl" />}>
                <div key={pathname} className="page-enter">
                  <Outlet />
                </div>
              </Suspense>
              <Footer />
            </main>
          </div>
        </div>

        {/* Phone bottom navigation */}
        <nav aria-label={t("nav.mobile")} className="pb-safe fixed inset-x-0 bottom-0 z-40 bg-surface/95 shadow-3 backdrop-blur-md lg:hidden">
          <ul className="mx-auto grid max-w-lg grid-cols-5">
            {MOBILE_NAV.map((item) => {
              const active = current === item;
              return (
                <li key={item}>
                  <Link
                    to={`/app/${item}`}
                    aria-current={active ? "page" : undefined}
                    className={`flex min-h-16 flex-col items-center justify-center gap-1 text-2xs font-medium ${active ? "text-on-accent-container" : "text-muted"}`}
                  >
                    <span className={`inline-flex h-8 w-14 items-center justify-center rounded-full transition-colors ${active ? "bg-accent-container" : ""}`}>
                      <NavIcon name={item} className="h-5 w-5" />
                    </span>
                    {t(`nav.${item}`)}
                  </Link>
                </li>
              );
            })}
            <li>
              <button
                type="button"
                onClick={() => setMore(true)}
                aria-expanded={more}
                aria-haspopup="dialog"
                className={`flex min-h-16 w-full flex-col items-center justify-center gap-1 text-2xs font-medium ${current && !MOBILE_NAV.includes(current) ? "text-on-accent-container" : "text-muted"}`}
              >
                <span className={`inline-flex h-8 w-14 items-center justify-center rounded-full ${current && !MOBILE_NAV.includes(current) ? "bg-accent-container" : ""}`}>
                  <Icon name="more" className="h-6 w-6" strokeWidth={2.6} />
                </span>
                {t("nav.more")}
              </button>
            </li>
          </ul>
        </nav>
        {more && <MoreSheet onClose={() => setMore(false)} />}
      </div>
    </ToastProvider>
  );
}
