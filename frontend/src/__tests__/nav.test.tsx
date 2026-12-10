import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Layout, MOBILE_NAV, NAV_GROUPS, navKeyFor } from "../components/Layout";
import { I18nProvider, type Lang } from "../i18n";
import { AuthProvider } from "../services/hooks";

function json(status: number, data: unknown): Response {
  return new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json" } });
}

let color = "green";
beforeEach(() => {
  localStorage.clear();
  color = "green";
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string) => {
      if (url === "/api/sources") return Promise.resolve(json(200, { system: { color, code: null, reason: { de: "Alles gut", en: "All good" } }, sources: [], loops: [], uptime_s: 1, paper_only: true }));
      if (url === "/api/public/info") return Promise.resolve(json(200, { start_capital_eur: "100", test_phase_days: 30, https: false }));
      if (url === "/api/auth/me") return Promise.resolve(json(200, { ok: true }));
      return Promise.resolve(json(404, { detail: "not mocked" }));
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const flush = async () => {
  await act(async () => {
    await new Promise((r) => setTimeout(r, 0));
  });
};

function renderAt(path: string, lang: Lang = "de") {
  return render(
    <I18nProvider lang={lang}>
      <AuthProvider>
        <MemoryRouter initialEntries={[path]}>
          <Routes>
            <Route path="/app" element={<Layout />}>
              <Route path="*" element={<p>Seite</p>} />
            </Route>
          </Routes>
        </MemoryRouter>
      </AuthProvider>
    </I18nProvider>,
  );
}

describe("navigation structure", () => {
  it("groups all eleven sections; the overview lives under the cockpit", () => {
    const items = NAV_GROUPS.flatMap((g) => g.items);
    expect(items).toEqual(["cockpit", "trading", "chains", "goal", "report", "proposals", "settings", "agents", "safety", "logs", "help"]);
    expect(navKeyFor("/app/overview")).toBe("cockpit");
    expect(navKeyFor("/app/logs")).toBe("logs");
    expect(MOBILE_NAV).toEqual(["cockpit", "trading", "goal", "safety"]);
  });

  it("desktop sidebar shows the group labels and marks the current page", async () => {
    renderAt("/app/overview");
    await flush();
    const main = screen.getByRole("navigation", { name: "Hauptnavigation" });
    for (const label of ["Überblick", "Mein Lauf", "System"]) expect(within(main).getByRole("group", { name: label })).toBeTruthy();
    const current = within(main).getByRole("link", { current: "page" });
    expect(current.textContent).toBe("Cockpit");
  });

  it("the sidebar collapses to icons and remembers it", async () => {
    renderAt("/app/cockpit");
    await flush();
    fireEvent.click(screen.getByRole("button", { name: "Seitenleiste einklappen" }));
    expect(localStorage.getItem("tulipa.nav")).toBe("collapsed");
    // labels stay available to screen readers
    expect(within(screen.getByRole("navigation", { name: "Hauptnavigation" })).getByRole("link", { name: "Handel" })).toBeTruthy();
    cleanup();
    renderAt("/app/cockpit");
    await flush();
    expect(screen.getByRole("button", { name: "Seitenleiste ausklappen" })).toBeTruthy();
  });

  it("phone: four quick links plus a 'Mehr' sheet with the rest", async () => {
    renderAt("/app/logs");
    await flush();
    const quick = screen.getByRole("navigation", { name: "Schnellnavigation" });
    expect(within(quick).getAllByRole("link").map((a) => a.textContent)).toEqual(["Cockpit", "Handel", "Ziel", "Sicherheit"]);
    fireEvent.click(within(quick).getByRole("button", { name: "Mehr" }));
    const sheet = screen.getByRole("dialog", { name: "Alle Bereiche" });
    const names = within(sheet)
      .getAllByRole("link")
      .map((a) => a.textContent);
    expect(names).toEqual(["Chains", "Bericht", "Vorschläge", "Einstellungen", "Agenten", "Live-Logs", "Hilfe & Glossar"]);
    expect(within(sheet).getByRole("button", { name: "Abmelden" })).toBeTruthy();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("the status chip leads to the safety page (Not-Aus) and is loud on warnings", async () => {
    color = "yellow";
    renderAt("/app/cockpit", "en");
    await flush();
    const chips = screen.getAllByRole("link", { name: /System status: Yellow/ });
    expect(chips.length).toBeGreaterThan(0);
    for (const chip of chips) {
      expect(chip.getAttribute("href")).toBe("/app/safety");
      expect(chip.className).toContain("ring-warn");
    }
  });

  it("the disclaimer is on every app page", async () => {
    renderAt("/app/help");
    await flush();
    expect(screen.getByRole("note").textContent).toContain("keine Finanzberatung");
  });
});
