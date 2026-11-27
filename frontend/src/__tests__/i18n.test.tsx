import { describe, expect, it } from "vitest";
import de from "../i18n/de.json";
import en from "../i18n/en.json";
import { glossaryKeys, glossaryTerm, translate } from "../i18n";

function keys(obj: unknown, prefix = ""): string[] {
  if (Array.isArray(obj) || typeof obj !== "object" || obj === null) return [prefix];
  return Object.entries(obj).flatMap(([k, v]) => keys(v, prefix ? `${prefix}.${k}` : k));
}

describe("i18n", () => {
  it("German and English have exactly the same keys", () => {
    expect(keys(en).sort()).toEqual(keys(de).sort());
  });

  it("translates with placeholders and falls back", () => {
    expect(translate("de", "overview.day", { day: 3, total: 30 })).toBe("Tag 3 von 30");
    expect(translate("en", "overview.day", { day: 3, total: 30 })).toBe("Day 3 of 30");
    expect(translate("en", "does.not.exist")).toBe("does.not.exist");
  });

  it("every glossary term has a name and one explanation sentence in both languages", () => {
    const required = ["slippage", "drawdown", "profit_factor", "win_rate", "stop_loss", "liquidity", "honeypot", "rug_pull"];
    for (const key of required) expect(glossaryKeys()).toContain(key);
    for (const key of glossaryKeys()) {
      for (const lang of ["de", "en"] as const) {
        const entry = glossaryTerm(lang, key);
        expect(entry).not.toBeNull();
        expect(entry?.[1].length).toBeGreaterThan(20);
      }
    }
  });

  it("contains the financial-advice disclaimer in both languages", () => {
    expect(de.app.disclaimer).toContain("keine Finanzberatung");
    expect(en.app.disclaimer).toContain("not financial advice");
  });
});
