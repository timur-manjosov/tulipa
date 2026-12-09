import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { NavIcon } from "../components/icons";
import { LazyEquityChart } from "../components/LazyEquityChart";
import { Skeleton, Tabs } from "../components/ui";
import { I18nProvider } from "../i18n";
import { api } from "../services/api";
import { isStale, STALE_AFTER_MS } from "../services/live";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("live connection honesty", () => {
  it("counts as stale only after the server was silent for longer than two pings", () => {
    expect(STALE_AFTER_MS).toBeGreaterThan(2 * 25_000);
    expect(isStale(1_000, 1_000 + STALE_AFTER_MS)).toBe(false);
    expect(isStale(1_000, 1_001 + STALE_AFTER_MS)).toBe(true);
  });
});

describe("api", () => {
  it("shares one request between identical GETs that run at the same time", async () => {
    const fetchMock = vi.fn(() => Promise.resolve(new Response(JSON.stringify({ ok: 1 }), { status: 200 })));
    vi.stubGlobal("fetch", fetchMock);
    const [a, b] = await Promise.all([api.get("/api/x"), api.get("/api/x")]);
    expect(a).toEqual({ ok: 1 });
    expect(b).toEqual({ ok: 1 });
    expect(fetchMock).toHaveBeenCalledTimes(1);
    await api.get("/api/x");
    expect(fetchMock).toHaveBeenCalledTimes(2);
    vi.unstubAllGlobals();
  });
});

describe("ui building blocks", () => {
  it("tabs mark the selected option and move with the arrow keys", () => {
    const onChange = vi.fn();
    render(<Tabs value="7d" options={["1d", "7d", "30d"] as const} onChange={onChange} label="Zeitraum" render={(v) => v} />);
    const tablist = screen.getByRole("tablist", { name: "Zeitraum" });
    expect(screen.getByRole("tab", { name: "7d" }).getAttribute("aria-selected")).toBe("true");
    fireEvent.keyDown(tablist, { key: "ArrowRight" });
    expect(onChange).toHaveBeenLastCalledWith("30d");
    fireEvent.keyDown(tablist, { key: "ArrowLeft" });
    expect(onChange).toHaveBeenLastCalledWith("1d");
  });

  it("skeleton announces loading once and hides its bars from screen readers", () => {
    render(
      <I18nProvider lang="de">
        <Skeleton lines={4} />
      </I18nProvider>,
    );
    const status = screen.getByRole("status");
    expect(status.textContent).toBe("Lädt …");
    expect(status.querySelectorAll('[aria-hidden="true"]').length).toBe(4);
  });

  it("navigation icons are decorative", () => {
    const { container } = render(<NavIcon name="cockpit" />);
    expect(container.querySelector("svg")?.getAttribute("aria-hidden")).toBe("true");
  });

  it("an equity curve with fewer than two points shows the empty state without loading the chart library", () => {
    render(
      <I18nProvider lang="en">
        <LazyEquityChart points={[{ ts: "2026-12-09T00:00:00Z", equity_eur: "100" }]} start="100" />
      </I18nProvider>,
    );
    expect(screen.getByText("No data yet – the bot is collecting information")).toBeTruthy();
  });
});
