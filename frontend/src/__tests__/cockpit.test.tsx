import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ActivityFeed, checklistItems, FunnelView, PositionCard, WarmupPanel } from "../components/cockpit";
import { MessageStack, StatusLight } from "../components/status";
import { I18nProvider } from "../i18n";
import { RangeTabs } from "../pages/Cockpit";
import { funnelStages, positionBar, reasonWidths } from "../services/cockpit";
import { formatDuration } from "../services/format";
import type { PipelineWindow, Position, SystemLight } from "../services/types";

afterEach(cleanup);

const de = (ui: React.ReactNode) => render(<I18nProvider lang="de">{ui}</I18nProvider>);
const en = (ui: React.ReactNode) => render(<I18nProvider lang="en">{ui}</I18nProvider>);

const windowData = (over: Partial<PipelineWindow> = {}): PipelineWindow => ({
  funnel: { found: 120, checked: 40, watched: 6, blocked: 1, bought: 1 },
  checks: 40,
  checks_per_hour: 40,
  found_per_hour: 120,
  wait_to_check_s: { median: 90, p90: 300 },
  wait_to_watch_s: { median: 600, p90: 900 },
  top_rejections: [
    { code: "TOO_NEW", count: 20, label: { de: "Noch zu jung", en: "Too new" } },
    { code: "LOW_LIQUIDITY", count: 5, label: { de: "Zu wenig Liquidität", en: "Not enough liquidity" } },
  ],
  ...over,
});

const position = (over: Partial<Position> = {}): Position => ({
  id: 1,
  chain: "solana",
  address: "So1",
  symbol: "TULIP",
  strategy: "listing_momentum",
  strategy_version: 1,
  opened_at: "2026-12-01T09:00:00Z",
  closed_at: null,
  entry_price_usd: "1",
  last_price_usd: "1.1",
  stop_price_usd: "0.9",
  tp_price_usd: "1.35",
  time_stop_at: "2026-12-01T11:00:00Z",
  qty: "2",
  cost_eur: "2",
  value_eur: "2.2",
  pnl_eur: "0.2",
  exit_reason: null,
  exit_price_usd: null,
  planned_loss_eur: "0.2",
  reason: { de: "", en: "" },
  url: "https://dexscreener.com/solana/pair",
  ...over,
});

describe("cockpit maths", () => {
  it("position bar: entry and price between stop (0 %) and target (100 %)", () => {
    const bar = positionBar("1", "1.1", "0.9", "1.35");
    expect(bar.state).toBe("between");
    expect(bar.entryPct).toBeCloseTo(22.22, 1);
    expect(bar.markerPct).toBeCloseTo(44.44, 1);
  });

  it("position bar: price below the stop is pinned to 0 and flagged", () => {
    expect(positionBar("1", "0.5", "0.9", "1.35")).toMatchObject({ markerPct: 0, state: "below_stop" });
  });

  it("position bar: price above the target is pinned to 100 and flagged", () => {
    expect(positionBar("1", "3", "0.9", "1.35")).toMatchObject({ markerPct: 100, state: "above_target" });
  });

  it("position bar: broken data never throws", () => {
    expect(positionBar(null, "1", "0.9", "1.35").state).toBe("unknown");
    expect(positionBar("1", "1", "1.35", "0.9").state).toBe("unknown");
  });

  it("funnel widths are relative to 'found', zero stays zero", () => {
    const stages = funnelStages({ found: 100, checked: 50, watched: 1, blocked: 0, bought: 0 });
    expect(stages.map((s) => s.widthPct)).toEqual([100, 50, 4, 0]);
    expect(funnelStages({ found: 0, checked: 0, watched: 0, blocked: 0, bought: 0 }).every((s) => s.widthPct === 0)).toBe(true);
    expect(reasonWidths([10, 5])).toEqual([100, 50]);
  });

  it("formats durations", () => {
    expect(formatDuration(35, "de")).toBe("35 s");
    expect(formatDuration(5400, "en")).toBe("1 h 30 min");
    expect(formatDuration(2 * 86_400 + 3600, "de")).toBe("2 T 1 h");
    expect(formatDuration(null, "de")).toBe("–");
  });
});

describe("cockpit components", () => {
  it("funnel shows stages, throughput and plain-text reasons", () => {
    de(<FunnelView data={windowData()} />);
    expect(screen.getByText("Gefunden")).toBeTruthy();
    expect(screen.getByText("120")).toBeTruthy();
    expect(screen.getByText("Noch zu jung")).toBeTruthy();
    expect(screen.getByText("40 / Std.")).toBeTruthy();
    expect(screen.getByText("1 min")).toBeTruthy(); // median wait 90 s
  });

  it("funnel without rejections explains instead of showing examples", () => {
    en(<FunnelView data={windowData({ top_rejections: [] })} />);
    expect(screen.getByText("Nothing was sorted out in this period yet.")).toBeTruthy();
  });

  it("position card: price below the stop", () => {
    const now = new Date("2026-12-01T10:00:00Z").getTime();
    de(<PositionCard p={position({ last_price_usd: "0.8", pnl_eur: "-0.4" })} now={now} />);
    expect(screen.getByText("unter dem Stopp – wird verkauft")).toBeTruthy();
    expect(screen.getByText("1 h 00 min")).toBeTruthy();
  });

  it("position card: price above the target, time stop due, link opens safely", () => {
    const now = new Date("2026-12-01T12:00:00Z").getTime();
    en(<PositionCard p={position({ last_price_usd: "2" })} now={now} />);
    expect(screen.getByText("above the target – will be sold")).toBeTruthy();
    expect(screen.getByText("due")).toBeTruthy();
    const link = screen.getByRole("link", { name: /Chart on DexScreener/ }) as HTMLAnchorElement;
    expect(link.rel).toContain("noopener");
  });

  it("empty activity feed shows the honest empty state", () => {
    de(<ActivityFeed items={[]} />);
    expect(screen.getByText("Noch keine Daten – der Bot sammelt gerade Informationen")).toBeTruthy();
  });

  it("range switcher marks the selection and reports changes", () => {
    const onChange = vi.fn();
    de(<RangeTabs value="7d" onChange={onChange} />);
    expect(screen.getByText("7T").getAttribute("aria-selected")).toBe("true");
    fireEvent.click(screen.getByText("Alles"));
    expect(onChange).toHaveBeenCalledWith("all");
  });
});

describe("status (C)", () => {
  const blue: SystemLight = {
    color: "blue",
    code: "TUL-108",
    reason: { de: "Aufwärmen – 1 von 4 Schritten erledigt.", en: "Warming up – 1 of 4 steps done." },
    others: [
      { code: "TUL-101", scope: "goplus", since: "2026-12-01T09:00:00Z", details: "", severity: "info" },
      { code: "TUL-106", scope: "base", since: "2026-12-01T09:00:00Z", details: "", severity: "warning" },
    ],
  };

  it("warm-up is shown in blue", () => {
    de(<StatusLight system={blue} />);
    expect(screen.getByText("Systemstatus: Blau (Aufwärmen)")).toBeTruthy();
  });

  it("other messages are collapsed behind one button", () => {
    en(<MessageStack system={blue} />);
    const button = screen.getByText("Show 2 more messages");
    expect(screen.getByText("(1 of them important)")).toBeTruthy();
    fireEvent.click(button);
    expect(screen.getByText("Hide other messages")).toBeTruthy();
    expect(screen.getAllByRole("article")).toHaveLength(2);
  });

  it("checklist: logged in means password set; steps follow the backend", () => {
    const items = checklistItems({
      warmup: { active: true, elapsed_s: 10, max_s: 300, selftest: {}, steps: [{ key: "fx", done: true, label: { de: "", en: "" } }] },
      foundTokens: true,
      watchedTokens: false,
      demoKeySet: false,
      https: false,
    });
    expect(items.map((i) => [i.key, i.done])).toEqual([
      ["password", true],
      ["sources", false],
      ["fx", true],
      ["found", true],
      ["watched", false],
    ]);
  });

  it("warm-up panel shows hints and can be dismissed", () => {
    const onDismiss = vi.fn();
    de(
      <WarmupPanel
        input={{ warmup: undefined, foundTokens: false, watchedTokens: false, demoKeySet: false, https: false }}
        onDismiss={onDismiss}
      />,
    );
    expect(screen.getByText(/CoinGecko-Demo-Key/)).toBeTruthy();
    expect(screen.getByText(/HTTPS/)).toBeTruthy();
    expect(screen.getByText(/etwa 1–5 Minuten/)).toBeTruthy();
    fireEvent.click(screen.getByText("Ausblenden"));
    expect(onDismiss).toHaveBeenCalled();
  });
});
