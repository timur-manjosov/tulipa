import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { Markdown } from "../components/Markdown";
import { Empty, Stat } from "../components/ui";
import { I18nProvider } from "../i18n";
import { nextDelay } from "../services/live";
import { formatEur } from "../services/format";

afterEach(cleanup);

describe("empty states", () => {
  it("shows the 'collecting information' text instead of example values", () => {
    render(
      <I18nProvider lang="de">
        <Empty />
      </I18nProvider>,
    );
    expect(screen.getByText("Noch keine Daten – der Bot sammelt gerade Informationen")).toBeTruthy();
  });

  it("renders English empty state", () => {
    render(
      <I18nProvider lang="en">
        <Empty />
      </I18nProvider>,
    );
    expect(screen.getByText("No data yet – the bot is collecting information")).toBeTruthy();
  });

  it("a stat without a value shows a dash", () => {
    render(
      <I18nProvider lang="de">
        <Stat label="Win Rate" value={formatEur(null, "de")} />
      </I18nProvider>,
    );
    expect(screen.getByText("–")).toBeTruthy();
  });
});

describe("markdown", () => {
  it("never renders raw HTML", () => {
    const { container } = render(<Markdown source={"# Title\n\n<img src=x onerror=alert(1)>\n\n- **bold** item"} />);
    expect(container.querySelector("img")).toBeNull();
    expect(container.querySelector("strong")?.textContent).toBe("bold");
    expect(container.textContent).toContain("<img src=x onerror=alert(1)>");
  });

  it("renders tables", () => {
    const { container } = render(<Markdown source={"| A | B |\n|---|---|\n| 1 | 2 |"} />);
    expect(container.querySelectorAll("td")).toHaveLength(2);
  });
});

describe("websocket reconnect", () => {
  it("backs off exponentially and caps at 30 s", () => {
    expect(nextDelay(0)).toBeLessThanOrEqual(1000);
    expect(nextDelay(3)).toBeGreaterThanOrEqual(4000);
    expect(nextDelay(20)).toBeLessThanOrEqual(30000);
  });
});
