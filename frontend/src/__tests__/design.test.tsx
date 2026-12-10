import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  Badge,
  Button,
  Card,
  ChainBadge,
  Chip,
  ConfirmDialog,
  Delta,
  Disclaimer,
  EmptyState,
  LanguageSwitch,
  ProgressBar,
  ProgressRing,
  Skeleton,
  Sparkline,
  Stat,
  Switch,
  Tabs,
  ThemeSwitch,
  ToastProvider,
} from "../components/ui";
import { I18nProvider } from "../i18n";
import { applyTheme, readTheme, resetThemeCache, setTheme, THEME_COLOR, THEME_KEY } from "../services/theme";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

beforeEach(() => {
  localStorage.clear();
  resetThemeCache();
  delete document.documentElement.dataset.theme;
  document.head.innerHTML =
    '<meta name="theme-color" media="(prefers-color-scheme: light)" content="#f4f5fa"><meta name="theme-color" media="(prefers-color-scheme: dark)" content="#0c0e17">';
});

const metas = () => Array.from(document.querySelectorAll<HTMLMetaElement>('meta[name="theme-color"]')).map((m) => m.content);

describe("theme", () => {
  it("defaults to the system setting (no data-theme, both meta colours)", () => {
    expect(readTheme()).toBe("system");
    applyTheme(readTheme());
    expect(document.documentElement.dataset.theme).toBeUndefined();
    expect(metas()).toEqual([THEME_COLOR.light, THEME_COLOR.dark]);
  });

  it("applies and remembers a manual choice", () => {
    setTheme("dark");
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(localStorage.getItem(THEME_KEY)).toBe("dark");
    expect(metas()).toEqual([THEME_COLOR.dark, THEME_COLOR.dark]);
    resetThemeCache();
    expect(readTheme()).toBe("dark");
    setTheme("system");
    expect(localStorage.getItem(THEME_KEY)).toBeNull();
    expect(document.documentElement.dataset.theme).toBeUndefined();
  });

  it("falls back to the system when localStorage is unavailable", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    expect(readTheme()).toBe("system");
    expect(() => setTheme("light")).not.toThrow();
    expect(document.documentElement.dataset.theme).toBe("light");
  });

  it("ignores unknown stored values", () => {
    localStorage.setItem(THEME_KEY, "purple");
    expect(readTheme()).toBe("system");
  });

  it("the switch shows the choice and changes it", () => {
    render(
      <I18nProvider lang="de">
        <ThemeSwitch />
      </I18nProvider>,
    );
    expect(screen.getByRole("button", { name: "Wie System" }).getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: "Dunkel" }));
    expect(screen.getByRole("button", { name: "Dunkel" }).getAttribute("aria-pressed")).toBe("true");
    expect(document.documentElement.dataset.theme).toBe("dark");
  });
});

function Gallery() {
  const [tab, setTab] = useState<"a" | "b">("a");
  const [on, setOn] = useState(false);
  return (
    <ToastProvider>
      <Card title="Karte" variant="hero">
        <Stat label="Kapital" value="100,47 €" size="lg" delta={<Delta value={0.47}>+0,47 €</Delta>} spark={[1, 2, 3]} />
        <Badge tone="success">ok</Badge>
        <Badge tone="danger">fehler</Badge>
        <ChainBadge chain="solana" />
        <Chip selected onClick={() => undefined} count={3}>
          Käufe
        </Chip>
        <Button variant="gradient">Los</Button>
        <ProgressBar percent={40} label="Fortschritt" />
        <ProgressRing percent={60} label="Ziel">
          60 %
        </ProgressRing>
        <Skeleton lines={2} />
        <Sparkline values={[1, 3, 2]} />
        <Tabs value={tab} options={["a", "b"] as const} onChange={setTab} label="Reiter" render={(v) => v.toUpperCase()} />
        <Switch checked={on} onChange={setOn} label="Schalter" />
        <EmptyState title="Leer">Noch nichts</EmptyState>
        <LanguageSwitch />
        <ThemeSwitch />
        <Disclaimer />
      </Card>
    </ToastProvider>
  );
}

describe("components render in both themes", () => {
  for (const theme of ["light", "dark"] as const) {
    it(`${theme}: every building block renders with its accessible roles`, () => {
      document.documentElement.dataset.theme = theme;
      render(
        <I18nProvider lang="de">
          <Gallery />
        </I18nProvider>,
      );
      expect(screen.getByRole("heading", { name: "Karte" })).toBeTruthy();
      expect(screen.getAllByRole("progressbar")).toHaveLength(2);
      expect(screen.getByRole("tablist", { name: "Reiter" })).toBeTruthy();
      expect(screen.getByRole("switch", { name: "Schalter" })).toBeTruthy();
      expect(screen.getByRole("note").textContent).toContain("keine Finanzberatung");
      expect(screen.getByRole("button", { name: /Käufe/ }).getAttribute("aria-pressed")).toBe("true");
    });
  }
});

describe("delta: sign and arrow, not colour alone", () => {
  it("gain shows an up arrow and the word for screen readers", () => {
    const { container } = render(
      <I18nProvider lang="de">
        <Delta value={1.5}>+1,50 €</Delta>
      </I18nProvider>,
    );
    expect(container.textContent).toContain("+1,50 €");
    expect(container.textContent).toContain("gestiegen");
    expect(container.querySelector("svg")).not.toBeNull();
  });

  it("loss shows a down arrow", () => {
    const { container } = render(
      <I18nProvider lang="en">
        <Delta value={-2}>−2.00 €</Delta>
      </I18nProvider>,
    );
    expect(container.textContent).toContain("down");
    expect(container.textContent).toContain("−2.00 €");
  });

  it("zero shows no arrow", () => {
    const { container } = render(
      <I18nProvider lang="de">
        <Delta value={0}>0,00 €</Delta>
      </I18nProvider>,
    );
    expect(container.querySelector("svg")).toBeNull();
  });
});

describe("tabs by keyboard", () => {
  function Harness() {
    const [value, setValue] = useState<"1T" | "7T" | "30T">("7T");
    return <Tabs value={value} options={["1T", "7T", "30T"] as const} onChange={setValue} label="Zeitraum" render={(v) => v} />;
  }
  it("arrow keys, Home and End move the selection; only the active tab is tabbable", () => {
    render(<Harness />);
    const list = screen.getByRole("tablist");
    const selected = () => screen.getAllByRole("tab").find((t) => t.getAttribute("aria-selected") === "true")?.textContent;
    expect(selected()).toBe("7T");
    fireEvent.keyDown(list, { key: "ArrowRight" });
    expect(selected()).toBe("30T");
    fireEvent.keyDown(list, { key: "ArrowRight" });
    expect(selected()).toBe("1T");
    fireEvent.keyDown(list, { key: "End" });
    expect(selected()).toBe("30T");
    fireEvent.keyDown(list, { key: "Home" });
    expect(selected()).toBe("1T");
    expect(screen.getAllByRole("tab").map((t) => t.tabIndex)).toEqual([0, -1, -1]);
  });
});

describe("confirm dialog by keyboard", () => {
  function Harness({ initialFocus }: { initialFocus?: "confirm" | "cancel" }) {
    const [open, setOpen] = useState(false);
    const [done, setDone] = useState(false);
    return (
      <I18nProvider lang="de">
        <button onClick={() => setOpen(true)}>Öffnen</button>
        {done && <p>bestätigt</p>}
        <ConfirmDialog
          open={open}
          danger
          initialFocus={initialFocus}
          text="Wirklich?"
          confirmLabel="Not-Aus"
          onConfirm={() => {
            setDone(true);
            setOpen(false);
          }}
          onCancel={() => setOpen(false)}
        />
      </I18nProvider>
    );
  }

  it("focuses inside, traps Tab, closes with Esc and returns focus", () => {
    render(<Harness />);
    const trigger = screen.getByRole("button", { name: "Öffnen" });
    trigger.focus();
    fireEvent.click(trigger);
    const dialog = screen.getByRole("alertdialog");
    expect(dialog.getAttribute("aria-modal")).toBe("true");
    const cancel = screen.getByRole("button", { name: "Abbrechen" });
    const confirm = screen.getByRole("button", { name: "Not-Aus" });
    expect(document.activeElement).toBe(cancel);
    confirm.focus();
    fireEvent.keyDown(document, { key: "Tab" });
    expect(document.activeElement).toBe(cancel);
    fireEvent.keyDown(document, { key: "Tab", shiftKey: true });
    expect(document.activeElement).toBe(confirm);
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(document.activeElement).toBe(trigger);
  });

  it("Not-Aus: one click opens, the confirm button has focus, Enter/click confirms", () => {
    render(<Harness initialFocus="confirm" />);
    fireEvent.click(screen.getByRole("button", { name: "Öffnen" }));
    const confirm = screen.getByRole("button", { name: "Not-Aus" });
    expect(document.activeElement).toBe(confirm);
    act(() => confirm.click());
    expect(screen.getByText("bestätigt")).toBeTruthy();
  });
});
