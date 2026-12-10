import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { ActivityFeed } from "../components/cockpit";
import { I18nProvider } from "../i18n";
import { feedCategory, groupFeed, groupSpanMinutes, groupText, type FeedItem } from "../services/activity";

afterEach(cleanup);

const item = (id: number, level: string, de: string, ts = `2026-12-01T10:${String(10 - id).padStart(2, "0")}:00Z`): FeedItem => ({
  id: `log-${id}`,
  ts,
  level,
  text: { de, en: de },
});
const pick = (t: FeedItem["text"]) => t.de;

describe("activity grouping", () => {
  it("merges the same message about different tokens and counts it", () => {
    const groups = groupFeed(
      [
        item(1, "decision", "S11212 (solana): Maximale Anzahl offener Positionen."),
        item(2, "decision", "S11218 (solana): Maximale Anzahl offener Positionen."),
        item(3, "decision", "S10975 (ethereum): Maximale Anzahl offener Positionen."),
        item(4, "info", "3 neue Token gefunden (solana: 3)"),
      ],
      pick,
    );
    expect(groups).toHaveLength(2);
    const [first] = groups;
    expect(first?.count).toBe(3);
    expect(first?.subjects).toEqual(["S11212 (solana)", "S11218 (solana)", "S10975 (ethereum)"]);
    expect(first && groupText(first)).toBe("Maximale Anzahl offener Positionen.");
    expect(first && groupSpanMinutes(first)).toBe(2);
  });

  it("identical messages merge, the same token keeps its full wording", () => {
    const groups = groupFeed([item(1, "decision", "S1 (base): Zu jung."), item(2, "decision", "S1 (base): Zu jung."), item(3, "info", "Neustart erkannt"), item(4, "info", "Neustart erkannt")], pick);
    expect(groups.map((g) => [groupText(g), g.count])).toEqual([
      ["S1 (base): Zu jung.", 2],
      ["Neustart erkannt", 2],
    ]);
  });

  it("does not merge across other messages or levels, and never merges different trades", () => {
    const groups = groupFeed(
      [
        item(1, "decision", "S1 (base): Zu jung."),
        item(2, "info", "Neustart erkannt"),
        item(3, "decision", "S2 (base): Zu jung."),
        item(4, "trade", "Paper-Kauf S3 (solana) für 1.72 €"),
        item(5, "trade", "Paper-Kauf S4 (solana) für 1.71 €"),
      ],
      pick,
    );
    expect(groups.map((g) => g.count)).toEqual([1, 1, 1, 1, 1]);
  });

  it("filter categories", () => {
    expect(feedCategory("trade")).toBe("trades");
    expect(feedCategory("decision")).toBe("rejections");
    expect(["info", "warning", "error", "watch"].map(feedCategory)).toEqual(["system", "system", "system", "system"]);
  });

  it("timeline shows the repeat count and filters by chip", () => {
    render(
      <I18nProvider lang="de">
        <ActivityFeed
          items={[
            item(1, "decision", "S1 (solana): Maximale Anzahl offener Positionen."),
            item(2, "decision", "S2 (solana): Maximale Anzahl offener Positionen."),
            item(3, "trade", "Paper-Kauf S3 (solana) für 1.72 €"),
          ]}
        />
      </I18nProvider>,
    );
    expect(screen.getByText("Maximale Anzahl offener Positionen.")).toBeTruthy();
    expect(screen.getByText(/2× in 1 Min\./)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Käufe\/Verkäufe/ }));
    expect(screen.queryByText("Maximale Anzahl offener Positionen.")).toBeNull();
    expect(screen.getByText("Paper-Kauf S3 (solana) für 1.72 €")).toBeTruthy();
    expect(screen.getByRole("button", { name: /Käufe\/Verkäufe/ }).getAttribute("aria-pressed")).toBe("true");
  });
});
