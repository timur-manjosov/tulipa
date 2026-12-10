/**
 * v1.3 page behaviour that the redesign must keep: Not-Aus without extra friction (one click +
 * ONE confirmation with focus on "confirm"), release still confirmation-required, password
 * show/hide, trade filters and the detail sheet (focus trap, Esc, focus return).
 */
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { I18nProvider, type Lang } from "../i18n";
import { LoginPage } from "../pages/Login";
import { SafetyPage } from "../pages/Safety";
import { TradingPage } from "../pages/Trading";
import { AuthProvider } from "../services/hooks";
import type { Position, Safety } from "../services/types";

type Call = { method: string; url: string; body: unknown };
let calls: Call[] = [];
let routes: Record<string, (body: unknown) => { status?: number; json: unknown }> = {};

function json(status: number, data: unknown): Response {
  return new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json" } });
}

beforeEach(() => {
  calls = [];
  routes = {};
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string, init?: RequestInit) => {
      const method = init?.method ?? "GET";
      const body = init?.body ? (JSON.parse(String(init.body)) as unknown) : null;
      calls.push({ method, url, body });
      const handler = routes[`${method} ${url}`];
      if (!handler) return Promise.resolve(json(404, { detail: "not mocked" }));
      const answer = handler(body);
      return Promise.resolve(json(answer.status ?? 200, answer.json));
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const wrap = (lang: Lang, ui: ReactNode) =>
  render(
    <I18nProvider lang={lang}>
      <MemoryRouter>{ui}</MemoryRouter>
    </I18nProvider>,
  );

const flush = async () => {
  await act(async () => {
    for (let i = 0; i < 5; i++) await Promise.resolve();
  });
};

const SAFETY: Safety = {
  day: "2026-12-10",
  day_start_equity_eur: "100",
  daily_loss_eur: "0.2",
  daily_loss_pct: "0.2",
  daily_limit_pct: "1",
  daily_limit_eur: "1",
  remaining_budget_eur: "0.8",
  max_risk_per_trade_pct: "0.25",
  max_position_pct: "10",
  manual_kill: false,
  manual_kill_at: null,
  daily_limit_active: false,
  system_halt: false,
  system_halt_reason: null,
  data_pause: false,
  warnings: [],
  sources: [{ name: "dexscreener", healthy: true, ok_count: 3, error_count: 0, last_ok_at: null, last_error: null }],
  events: [],
  system: { color: "green", code: null, reason: { de: "Alles läuft.", en: "All good." } },
};

describe("Not-Aus (safety page)", () => {
  it("activation: one click, ONE danger dialog with focus on confirm, then the API call", async () => {
    routes["GET /api/safety"] = () => ({ json: SAFETY });
    routes["POST /api/safety/killswitch"] = () => ({ json: { ok: true } });
    wrap("de", <SafetyPage />);
    await flush();
    fireEvent.click(screen.getByRole("button", { name: "NOT-AUS" }));
    const dialog = screen.getByRole("alertdialog");
    const confirm = within(dialog).getByRole("button", { name: "NOT-AUS" });
    expect(document.activeElement).toBe(confirm);
    fireEvent.click(confirm);
    await flush();
    const post = calls.find((c) => c.method === "POST");
    expect(post).toEqual({ method: "POST", url: "/api/safety/killswitch", body: { action: "activate", confirm: true } });
  });

  it("release stays confirmation-required and focuses cancel first", async () => {
    routes["GET /api/safety"] = () => ({ json: { ...SAFETY, manual_kill: true, manual_kill_at: "2026-12-10T08:00:00Z" } });
    wrap("en", <SafetyPage />);
    await flush();
    expect(screen.getByText(/is ACTIVE/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /release/i }));
    const dialog = screen.getByRole("alertdialog");
    expect(document.activeElement).toBe(within(dialog).getByRole("button", { name: /cancel/i }));
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(calls.some((c) => c.method === "POST")).toBe(false);
  });
});

describe("login", () => {
  it("password can be shown and hidden again", async () => {
    routes["GET /api/auth/me"] = () => ({ status: 401, json: { detail: "no" } });
    render(
      <I18nProvider lang="de">
        <AuthProvider>
          <MemoryRouter>
            <LoginPage />
          </MemoryRouter>
        </AuthProvider>
      </I18nProvider>,
    );
    await flush();
    const input = screen.getByLabelText("Passwort");
    expect(input.getAttribute("type")).toBe("password");
    fireEvent.click(screen.getByRole("button", { name: "Passwort anzeigen" }));
    expect(input.getAttribute("type")).toBe("text");
    fireEvent.click(screen.getByRole("button", { name: "Passwort verbergen" }));
    expect(input.getAttribute("type")).toBe("password");
  });
});

const pos = (id: number, pnl: string, symbol: string): Position => ({
  id,
  chain: "solana",
  address: `addr${id}`,
  symbol,
  strategy: "momentum",
  strategy_version: 1,
  opened_at: "2026-12-10T07:00:00Z",
  closed_at: "2026-12-10T08:00:00Z",
  entry_price_usd: "0.001",
  last_price_usd: "0.001",
  stop_price_usd: "0.0009",
  tp_price_usd: "0.0013",
  time_stop_at: "2026-12-10T09:00:00Z",
  qty: "1000",
  cost_eur: "5",
  value_eur: "5",
  pnl_eur: pnl,
  exit_reason: "take_profit",
  exit_price_usd: "0.0012",
  planned_loss_eur: "0.25",
  reason: { de: "", en: "" },
  url: null,
});

describe("trading", () => {
  it("filters closed trades by result and opens a detail sheet with focus return", async () => {
    routes["GET /api/positions?status=open"] = () => ({ json: { positions: [] } });
    routes["GET /api/positions?status=closed&limit=200"] = () => ({ json: { positions: [pos(1, "0.5", "WIN"), pos(2, "-0.3", "LOSS")] } });
    wrap("en", <TradingPage />);
    await flush();
    // Table (desktop) and list (phone) are both in the DOM; count the table rows.
    const table = screen.getByRole("table");
    expect(within(table).getAllByRole("row")).toHaveLength(3);
    fireEvent.click(screen.getByRole("button", { name: /Losses/ }));
    expect(within(screen.getByRole("table")).getAllByRole("row")).toHaveLength(2);
    expect(within(screen.getByRole("table")).queryByText("WIN")).toBeNull();

    const trigger = within(screen.getByRole("table")).getByRole("button", { name: /LOSS/ });
    trigger.focus();
    fireEvent.click(trigger);
    const sheet = screen.getByRole("dialog");
    expect(within(sheet).getByText("Target")).toBeTruthy();
    expect(sheet.contains(document.activeElement)).toBe(true);
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(document.activeElement).toBe(trigger);
  });
});
