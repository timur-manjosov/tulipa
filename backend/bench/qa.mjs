// Browser checks for the dashboard (v1.3, docs/DESIGN.md "Barrierefreiheit"). Development tool only.
// Started by `python -m bench.screenshots --qa`; configuration comes from the SHOTS_* variables.
// Every number printed here is measured in Chromium against the demo – nothing is estimated.
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const env = process.env;
const base = env.SHOTS_BASE;
const password = env.SHOTS_PASSWORD;
const APP_PAGES = ["cockpit", "overview", "goal", "chains", "trading", "agents", "safety", "proposals", "report", "logs", "settings", "help"];
const pages = env.SHOTS_PAGES ? env.SHOTS_PAGES.split(",").filter(Boolean) : ["start", "login", ...APP_PAGES];
const themes = env.SHOTS_THEMES ? env.SHOTS_THEMES.split(",").filter(Boolean) : ["light", "dark"];

const problems = [];
const rows = [];

async function login(page) {
  await page.goto(`${base}/login`);
  await page.fill('input[type="password"]', password);
  await page.keyboard.press("Enter");
  await page.waitForURL(/\/app/);
}

const url = (key) => (key === "start" ? "/" : key === "login" ? "/login" : `/app/${key}`);

/** Cumulative layout shift of a fresh load (buffered PerformanceObserver), after 2.5 s. */
async function cls(page, key) {
  await page.addInitScript(() => {
    window.__cls = 0;
    new PerformanceObserver((list) => {
      for (const e of list.getEntries()) if (!e.hadRecentInput) window.__cls += e.value;
    }).observe({ type: "layout-shift", buffered: true });
  });
  await page.goto(`${base}${url(key)}`);
  await page.waitForTimeout(2500);
  return page.evaluate(() => window.__cls);
}

const overflow = (page) => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);

/** Visible interactive elements smaller than 44 × 44 CSS px (inline links in running text and .hit-44 excluded). */
const smallTargets = (page) =>
  page.evaluate(() => {
    const out = [];
    for (const el of document.querySelectorAll("a[href], button, input, select, textarea, summary, [role=tab]")) {
      const r = el.getBoundingClientRect();
      // Hidden-until-focused elements (skip link: 1 × 1 px clip) are checked by the focus test instead.
      if (r.width <= 1 || r.height <= 1) continue;
      if (el.closest(".hit-44") || el.classList.contains("hit-44")) continue;
      if (el.tagName === "A" && el.closest("p, li") && getComputedStyle(el).display === "inline") continue;
      if (el.type === "checkbox" || el.type === "radio") {
        const label = el.closest("label");
        if (label && label.getBoundingClientRect().height >= 44) continue;
      }
      if (r.width < 44 - 0.5 || r.height < 44 - 0.5) {
        out.push(`${el.tagName.toLowerCase()}「${(el.getAttribute("aria-label") || el.textContent || "").trim().slice(0, 30)}」${Math.round(r.width)}×${Math.round(r.height)}`);
      }
    }
    return out;
  });

/** Tab through the page; every focused element must show an outline or a ring. */
async function focusCheck(page, steps = 30) {
  const invisible = [];
  await page.evaluate(() => document.activeElement instanceof HTMLElement && document.activeElement.blur());
  for (let i = 0; i < steps; i++) {
    await page.keyboard.press("Tab");
    const info = await page.evaluate(() => {
      const el = document.activeElement;
      if (!el || el === document.body) return null;
      const s = getComputedStyle(el);
      const visible = (s.outlineStyle !== "none" && parseFloat(s.outlineWidth) >= 2) || (s.boxShadow && s.boxShadow !== "none");
      return { visible, name: `${el.tagName.toLowerCase()}「${(el.getAttribute("aria-label") || el.textContent || "").trim().slice(0, 30)}」` };
    });
    if (info && !info.visible) invisible.push(info.name);
  }
  return [...new Set(invisible)];
}

const landmarks = (page) =>
  page.evaluate(() => ({
    main: document.querySelectorAll("main").length,
    nav: document.querySelectorAll("nav").length,
    banner: document.querySelectorAll("header:not(main header):not(section header):not(article header)").length,
    contentinfo: document.querySelectorAll("footer").length,
    h1: document.querySelectorAll("h1").length,
  }));

const disclaimer = (page) => page.evaluate(() => /keine Finanzberatung|not financial advice|no financial advice/i.test(document.body.innerText));

const runningAnimations = (page) =>
  page.evaluate(() => document.getAnimations().filter((a) => a.playState === "running" && (a.effect?.getTiming().duration ?? 0) > 1).length);

async function run() {
  const browser = await chromium.launch();
  for (const theme of themes) {
    for (const lang of ["de", "en"]) {
      const want = lang === "de" ? pages : pages.filter((p) => ["start", "cockpit", "safety"].includes(p));
      const mk = (opts = {}) =>
        browser.newContext({ viewport: { width: 1440, height: 900 }, colorScheme: theme, locale: lang === "de" ? "de-DE" : "en-US", ...opts }).then(async (c) => {
          await c.addInitScript(([l]) => {
            try {
              localStorage.setItem("tulipa.lang", l);
            } catch {
              /* ignore */
            }
          }, [lang]);
          return c;
        });
      for (const key of want) {
        const tag = `${key}/${lang}/${theme}`;
        // 1) layout shift on a fresh load
        const c1 = await mk();
        const p1 = await c1.newPage();
        if (!["start", "login"].includes(key)) await login(p1);
        const shift = await cls(p1, key);
        // 2) targets, focus, landmarks, disclaimer at desktop size
        const small = await smallTargets(p1);
        const lm = await landmarks(p1);
        const note = await disclaimer(p1);
        const focus = key === "cockpit" || key === "safety" || key === "login" || key === "settings" ? await focusCheck(p1) : [];
        await c1.close();
        // 3) 200 % zoom = half the CSS viewport (720 × 450), and 320 px reflow
        const c2 = await mk({ viewport: { width: 720, height: 450 }, deviceScaleFactor: 2 });
        const p2 = await c2.newPage();
        if (!["start", "login"].includes(key)) await login(p2);
        await p2.goto(`${base}${url(key)}`);
        await p2.waitForTimeout(1500);
        const zoom = await overflow(p2);
        await p2.setViewportSize({ width: 320, height: 640 });
        await p2.waitForTimeout(500);
        const reflow = await overflow(p2);
        await c2.close();
        // 4) reduced motion: nothing keeps moving
        const c3 = await mk({ reducedMotion: "reduce" });
        const p3 = await c3.newPage();
        if (!["start", "login"].includes(key)) await login(p3);
        await p3.goto(`${base}${url(key)}`);
        await p3.waitForTimeout(1500);
        const anim = await runningAnimations(p3);
        await c3.close();

        rows.push({ tag, shift, zoom, reflow, small: small.length, focus: focus.length, anim, note, lm });
        if (shift > 0.1) problems.push(`${tag}: layout shift ${shift.toFixed(3)}`);
        if (zoom > 1) problems.push(`${tag}: overflow at 200 % zoom ${zoom}px`);
        if (reflow > 1) problems.push(`${tag}: overflow at 320 px ${reflow}px`);
        if (small.length) problems.push(`${tag}: targets < 44 px: ${small.slice(0, 6).join(", ")}${small.length > 6 ? ` (+${small.length - 6})` : ""}`);
        if (focus.length) problems.push(`${tag}: focus not visible: ${focus.join(", ")}`);
        if (anim) problems.push(`${tag}: ${anim} running animations with reduced motion`);
        if (!note) problems.push(`${tag}: disclaimer missing`);
        if (!lm.main || lm.h1 !== 1 || !lm.contentinfo) problems.push(`${tag}: landmarks ${JSON.stringify(lm)}`);
      }
    }
  }
  await browser.close();
  console.log("| Seite | CLS | Überlauf 200 % | Überlauf 320 px | Ziele < 44 px | Fokus unsichtbar | Animationen (reduziert) | Hinweis |");
  console.log("|---|---|---|---|---|---|---|---|");
  for (const r of rows) console.log(`| ${r.tag} | ${r.shift.toFixed(3)} | ${r.zoom} | ${r.reflow} | ${r.small} | ${r.focus} | ${r.anim} | ${r.note ? "✓" : "✗"} |`);
  console.log(problems.length ? `\nBefunde / findings (${problems.length}):\n  ${problems.join("\n  ")}` : "\nKeine Befunde / no findings.");
}

run().catch((e) => {
  console.error(e);
  process.exit(1);
});
