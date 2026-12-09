import { describe, expect, it } from "vitest";

// Intl uses non-breaking spaces; compare with normal spaces.
const n = (s: string) => s.replace(/[\u00a0\u202f]/g, " ");
import { DASH, formatEur, formatPct, formatSignedEur, formatUsdPrice, pnlClass, shortAddress, toNumber } from "../services/format";

describe("format", () => {
  it("shows a dash for missing values, never a fake 0", () => {
    expect(formatEur(null, "de")).toBe(DASH);
    expect(formatPct(undefined, "en")).toBe(DASH);
    expect(formatUsdPrice("", "de")).toBe(DASH);
    expect(toNumber("abc")).toBeNull();
  });

  it("formats euro in German and English", () => {
    expect(n(formatEur("100", "de"))).toBe("100,00 €");
    expect(n(formatEur("100", "en"))).toBe("€100.00");
    expect(n(formatSignedEur("-0.25", "de"))).toBe("−0,25 €");
    expect(n(formatSignedEur("1.5", "en"))).toBe("+€1.50");
  });

  it("formats percentages and tiny token prices", () => {
    expect(n(formatPct("1000", "de", 0, true))).toBe("+1.000 %");
    expect(n(formatPct("-2.5", "en", 1))).toBe("−2.5 %");
    expect(formatUsdPrice("0.00000083622", "en")).toBe("$0.0000008362");
    expect(formatUsdPrice("1729.38", "en")).toBe("$1,729.38");
  });

  it("colours profit and loss", () => {
    expect(pnlClass("1")).toBe("text-success");
    expect(pnlClass("-1")).toBe("text-danger");
    expect(pnlClass(null)).toBe("text-muted");
    expect(shortAddress("So11111111111111111111111111111111111111112")).toBe("So111…1112");
  });
});

describe("axisTick", () => {
  it("shows the time of day for short spans and the date for long ones (Berlin time)", async () => {
    const { axisTick } = await import("../services/format");
    const t = Date.UTC(2026, 11, 9, 9, 5);
    expect(axisTick(t, 6 * 3600_000, "de")).toBe("10:05");
    expect(axisTick(t, 7 * 24 * 3600_000, "de")).toBe("09.12.");
  });
});
