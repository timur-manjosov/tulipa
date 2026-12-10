/**
 * v1.2 profile UI. The fixture is the real GET /api/profile answer for the standard
 * profile (recorded from the backend), so the frontend is tested against the true contract.
 */
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { CHECK_DEBOUNCE_MS, ConsequenceList, formatSetting, goalText, presetOf, ProfileReminder, ProfileSettings } from "../components/profile";
import { I18nProvider, translate, type Lang } from "../i18n";
import { GoalPage } from "../pages/Goal";
import { StartPage } from "../pages/Start";
import { AuthProvider } from "../services/hooks";
import { eurText } from "../services/format";
import type { Assessment, Goal, ProfileData } from "../services/types";
import fixture from "./fixtures/profile.json";

const PROFILE = fixture as unknown as ProfileData;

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
  vi.useRealTimers();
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

const GOAL: Goal = {
  target_eur: "1000",
  equity_eur: "100",
  net_profit_total_eur: "0",
  required_monthly_return_pct: "1000",
  capital_table: [{ monthly_return_pct: "10", capital_needed_eur: "10000" }],
  enough_data: false,
  min_trades: 30,
  min_days: 7,
  trades: 0,
  days_running: "0.5",
  net_profit_eur: "0",
  costs_eur: "0",
  gross_before_costs_eur: "0",
  losses_eur: "0",
  monthly_net_eur: null,
  actual_monthly_return_pct: null,
  gap_eur: null,
  factor_missing: null,
  verdict: "insufficient_data",
  has_goal: true,
  goal_days: 30,
  required_period_return_pct: "1000",
  period_net_eur: null,
  actual_period_return_pct: null,
} as Goal;

// v1.1.0 texts, copied literally from the v1.1.0 dictionaries: the standard profile must read word for word the same.
const V110 = {
  de: {
    title: "Ziel: 1.000 € netto pro Monat",
    required: "Bei {capital} Kapital wären {pct} pro Monat nötig, um 1.000 € netto zu verdienen. Das ist mit diesem Kapital realistisch nicht erreichbar.",
    virtual: "100 € virtuell",
    test: "30 Tage Testphase",
  },
  en: {
    title: "Goal: €1,000 net per month",
    required: "With {capital} of capital, {pct} per month would be needed to earn €1,000 net. That is not realistically achievable with this capital.",
    virtual: "€100 virtual",
    test: "30-day test phase",
  },
} as const;

describe("standard profile reads exactly like v1.1.0", () => {
  for (const lang of ["de", "en"] as const) {
    it(`goal page (${lang})`, async () => {
      routes["GET /api/goal"] = () => ({ json: GOAL });
      routes["GET /api/profile"] = () => ({ json: PROFILE });
      wrap(lang, <GoalPage />);
      await flush();
      expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(V110[lang].title);
      const capital = new Intl.NumberFormat(lang === "de" ? "de-DE" : "en-GB", { style: "currency", currency: "EUR" }).format(100);
      const pct = lang === "de" ? "+1.000 %" : "+1,000 %";
      const expected = V110[lang].required.replace("{capital}", capital).replace("{pct}", pct);
      await screen.findByText(/^(Aus|€100\.00 should)/);
      const paragraph = Array.from(document.querySelectorAll("p")).find((p) => /^(Bei|With) /.test(p.textContent ?? ""));
      expect(paragraph?.textContent).toBe(expected);
    });

    it(`start page badges (${lang})`, async () => {
      routes["GET /api/public/info"] = () => ({
        json: { product: "Y NOT AI TRADING", paper_only: true, start_capital_eur: "100", test_phase_days: 30, has_password: true, language: lang, https: false },
      });
      routes["GET /api/auth/me"] = () => ({ status: 401, json: { detail: "no" } });
      render(
        <I18nProvider lang={lang}>
          <AuthProvider>
            <MemoryRouter>
              <StartPage />
            </MemoryRouter>
          </AuthProvider>
        </I18nProvider>,
      );
      await flush();
      expect(screen.getByText(V110[lang].virtual)).toBeTruthy();
      expect(screen.getByText(V110[lang].test)).toBeTruthy();
    });
  }

  it("templates with the standard values give the old strings", () => {
    expect(translate("de", "goal.title", { target: eurText("1000", "de") })).toBe(V110.de.title);
    expect(translate("en", "goal.title", { target: eurText("1000", "en") })).toBe(V110.en.title);
    expect(translate("de", "start.badgeVirtual", { capital: eurText("100", "de") })).toBe(V110.de.virtual);
    expect(translate("en", "start.badgeTest", { days: 30 })).toBe(V110.en.test);
    // further fixed "30" texts of v1.1.0 (overview card, report page)
    expect(translate("de", "overview.testPhase", { days: 30 })).toBe("30-Tage-Testphase");
    expect(translate("en", "overview.testPhase", { days: 30 })).toBe("30-day test phase");
    expect(translate("de", "report.title", { days: 30 })).toBe("30-Tage-Bericht");
    expect(translate("en", "report.title", { days: 30 })).toBe("30-day report");
    expect(translate("de", "report.interim", { days: 30 })).toBe("Zwischenstand – der endgültige Bericht wird nach Tag 30 automatisch erstellt.");
    expect(translate("en", "report.interim", { days: 30 })).toBe("Interim – the final report is created automatically after day 30.");
  });
});

describe("dynamic goal texts", () => {
  it("other capital and period", () => {
    const t = (key: string, vars?: Record<string, string | number>) => translate("de", key, vars);
    expect(goalText(t, "de", "50", "14")).toBe("50 € netto in 14 Tagen");
    expect(goalText(t, "de", "0", "30")).toBe("kein Ziel");
    expect(eurText("250.5", "de")).toBe("250,50 €");
    expect(eurText("2500", "en")).toBe("€2,500");
  });

  it("goal page without a goal stays calm", async () => {
    routes["GET /api/goal"] = () => ({ json: { ...GOAL, target_eur: "0", has_goal: false, verdict: "no_goal", capital_table: [] } });
    routes["GET /api/profile"] = () => ({ json: { ...PROFILE, assessment: { ...PROFILE.assessment, findings: [] } } });
    wrap("de", <GoalPage />);
    await flush();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Kein Gewinnziel gesetzt");
    expect(screen.queryByText(/realistisch nicht erreichbar/)).toBeNull();
    expect(screen.queryByText("Kapitalbedarf")).toBeNull();
  });

  it("goal in 14 days without a severe note shows no 'unrealistic' sentence", async () => {
    routes["GET /api/goal"] = () => ({ json: { ...GOAL, target_eur: "5", goal_days: 14, required_period_return_pct: "5" } });
    routes["GET /api/profile"] = () => ({ json: { ...PROFILE, assessment: { ...PROFILE.assessment, findings: [] } } });
    wrap("de", <GoalPage />);
    await flush();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Ziel: 5 € netto in 14 Tagen");
    expect(screen.queryByText(/realistisch nicht erreichbar/)).toBeNull();
    expect(screen.getByText("Rendite pro 14 Tage")).toBeTruthy();
  });
});

describe("helpers", () => {
  it("formats stored values for people", () => {
    const spec = (key: string) => PROFILE.specs.find((s) => s.key === key);
    expect(formatSetting(spec("start_capital_eur"), "1000", "de")).toBe("1.000 €");
    expect(formatSetting(spec("max_risk_per_trade_pct"), "0.25", "de")).toBe("0,25 %");
    expect(formatSetting(spec("chains"), "solana,base", "en")).toBe("solana, base");
  });

  it("shows the real position share when the risk budget binds (bold preset at 100 €)", () => {
    const bold = PROFILE.presets.mutig?.consequences;
    if (!bold) throw new Error("fixture without bold preset");
    wrap("de", <ConsequenceList c={bold} capital="100" />);
    expect(screen.getByText("Pro Trade höchstens 4,85 € (4,85 % vom Kapital)")).toBeTruthy();
  });

  it("recognises presets numerically", () => {
    expect(presetOf(PROFILE.values, PROFILE.presets)).toBe("standard");
    expect(presetOf({ ...PROFILE.values, ...PROFILE.presets.mutig?.values }, PROFILE.presets)).toBe("mutig");
    expect(presetOf({ ...PROFILE.values, max_position_pct: "2.0" }, PROFILE.presets)).toBe("standard");
    expect(presetOf({ ...PROFILE.values, max_position_pct: "3" }, PROFILE.presets)).toBe("custom");
  });
});

describe("settings: risk profile", () => {
  const severe: Assessment = {
    ...PROFILE.assessment,
    needs_confirmation: true,
    max_severity: "severe",
    findings: [
      {
        code: "PLA-RR",
        severity: "severe",
        symbol: "■",
        title: { de: "Chance-Risiko kaum erreichbar", en: "Reward-to-risk hardly reachable" },
        text: { de: "Zeile eins\nZeile zwei", en: "Line one\nLine two" },
        params: {},
        suggestion: { min_reward_risk: "2" },
      },
    ],
  };

  it("shows presets with euro amounts, checks debounced and live-announces the result", async () => {
    vi.useFakeTimers();
    routes["GET /api/profile"] = () => ({ json: PROFILE });
    routes["POST /api/profile/check"] = () => ({ json: PROFILE.assessment });
    wrap("de", <ProfileSettings />);
    await flush();
    const tabs = screen.getByRole("tablist", { name: "Risikoprofil wählen" });
    const standard = within(tabs).getByRole("tab", { name: /Standard/ });
    expect(standard.getAttribute("aria-selected")).toBe("true");
    expect(standard.textContent).toContain("2,00");
    expect(within(tabs).getByRole("tab", { name: /Vorsichtig/ }).textContent).toContain("0,97"); // risk limit binds (D37)
    expect(screen.getAllByText("100 €")[0]?.previousSibling?.textContent).toBe("Startkapital");

    await act(async () => {
      vi.advanceTimersByTime(CHECK_DEBOUNCE_MS + 10);
    });
    calls = [];
    const input = screen.getByLabelText(/Höchstes Risiko pro Trade/);
    fireEvent.change(input, { target: { value: "0.3" } });
    fireEvent.change(input, { target: { value: "0.35" } });
    fireEvent.change(input, { target: { value: "0.4" } });
    await act(async () => {
      vi.advanceTimersByTime(CHECK_DEBOUNCE_MS - 50);
    });
    expect(calls.filter((c) => c.url === "/api/profile/check")).toHaveLength(0);
    await act(async () => {
      vi.advanceTimersByTime(60);
    });
    await flush();
    const checks = calls.filter((c) => c.url === "/api/profile/check");
    expect(checks).toHaveLength(1);
    expect((checks[0]?.body as { values: Record<string, string> }).values.max_risk_per_trade_pct).toBe("0.4");
    expect(screen.getByRole("tab", { name: /Eigene Werte/ }).getAttribute("aria-selected")).toBe("true");
    const live = document.querySelector('[aria-live="polite"]');
    expect(live?.textContent).toContain("3 Hinweise");
  });

  it("a severe note needs the tick, then the save sends accept_warnings", async () => {
    routes["GET /api/profile"] = () => ({ json: { ...PROFILE, meta: { ...PROFILE.meta, confirmed: true } } });
    routes["POST /api/profile/check"] = () => ({ json: severe });
    routes["PUT /api/profile"] = () => ({
      json: { changed: { min_reward_risk: { old: "2", new: "6" } }, restart_required: false, restart_scheduled: false, restart_hint: null, findings: [], values: PROFILE.values, rev: 2 },
    });
    wrap("de", <ProfileSettings />);
    await flush();
    fireEvent.change(screen.getByLabelText(/Mindest-Chance-Risiko/), { target: { value: "6" } });
    await act(async () => {
      await new Promise((r) => setTimeout(r, CHECK_DEBOUNCE_MS + 20));
    });
    await flush();
    expect(screen.getByText("Zeile zwei")).toBeTruthy();
    const save = screen.getByRole("button", { name: "Speichern" });
    expect((save as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("checkbox", { name: /schweren Hinweis/ }));
    expect((save as HTMLButtonElement).disabled).toBe(false);
    fireEvent.click(save);
    await flush();
    const put = calls.find((c) => c.method === "PUT");
    expect(put?.body).toEqual({ values: { min_reward_risk: "6" }, accept_warnings: true });
  });

  it("an unconfirmed profile can be confirmed without changes", async () => {
    routes["GET /api/profile"] = () => ({ json: PROFILE });
    routes["POST /api/profile/check"] = () => ({ json: PROFILE.assessment });
    routes["PUT /api/profile"] = () => ({
      json: { changed: {}, restart_required: false, restart_scheduled: false, restart_hint: null, findings: [], values: PROFILE.values, rev: 1 },
    });
    wrap("en", <ProfileSettings />);
    await flush();
    fireEvent.click(screen.getByRole("button", { name: "Confirm settings" }));
    await flush();
    expect(calls.find((c) => c.method === "PUT")?.body).toEqual({ values: {}, accept_warnings: false });
  });

  it("start capital changes only through the new-run dialog, which sends confirm: true", async () => {
    routes["GET /api/profile"] = () => ({ json: PROFILE });
    routes["POST /api/profile/check"] = () => ({ json: PROFILE.assessment });
    routes["POST /api/profile/newrun"] = () => ({ json: { ok: true, values: PROFILE.values, restart_scheduled: true } });
    wrap("de", <ProfileSettings />);
    await flush();
    expect(screen.queryByLabelText(/^Startkapital/)).toBeNull(); // no free input outside the dialog
    fireEvent.click(screen.getByRole("button", { name: "Neuen Testlauf starten …" }));
    const dialog = screen.getByRole("dialog", { name: "Neuen Testlauf starten" });
    fireEvent.change(within(dialog).getByLabelText(/Neues Startkapital/), { target: { value: "500" } });
    await act(async () => {
      await new Promise((r) => setTimeout(r, CHECK_DEBOUNCE_MS + 20));
    });
    await flush();
    const check = calls.filter((c) => c.url === "/api/profile/check").at(-1);
    expect((check?.body as { values: Record<string, string> }).values.start_capital_eur).toBe("500");
    fireEvent.click(within(dialog).getByRole("button", { name: "Testlauf neu starten" }));
    await flush();
    expect(calls.find((c) => c.url === "/api/profile/newrun")?.body).toEqual({ values: { start_capital_eur: "500" }, confirm: true, accept_warnings: false });
  });

  it("shows server-side validation as an error card (TUL-705)", async () => {
    routes["GET /api/profile"] = () => ({ json: PROFILE });
    routes["POST /api/profile/check"] = () => ({
      status: 400,
      json: { detail: { code: "TUL-705", key: "max_open_positions", message: { de: "Bitte eine ganze Zahl ab 1.", en: "Please a whole number from 1." } } },
    });
    wrap("de", <ProfileSettings />);
    await flush();
    fireEvent.change(screen.getByLabelText(/Offene Positionen/), { target: { value: "0" } });
    await act(async () => {
      await new Promise((r) => setTimeout(r, CHECK_DEBOUNCE_MS + 20));
    });
    await flush();
    expect(screen.getAllByText(/Bitte eine ganze Zahl ab 1\./).length).toBeGreaterThan(0);
    expect((screen.getByRole("button", { name: "Speichern" }) as HTMLButtonElement).disabled).toBe(true);
  });
});

describe("cockpit reminder", () => {
  it("asks to check the settings while the profile is unconfirmed", async () => {
    routes["GET /api/profile"] = () => ({ json: PROFILE });
    wrap("de", <ProfileReminder />);
    await flush();
    expect(screen.getByText("Prüfe deine Einstellungen")).toBeTruthy();
    expect(screen.getByText(/100 € Spielgeld und dem Ziel „1.000 € netto pro Monat“/)).toBeTruthy();
  });

  it("stays hidden once confirmed", async () => {
    routes["GET /api/profile"] = () => ({ json: { ...PROFILE, meta: { ...PROFILE.meta, confirmed: true } } });
    const { container } = wrap("de", <ProfileReminder />);
    await flush();
    expect(container.textContent).toBe("");
  });
});
