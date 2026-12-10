// Browser driver for bench/screenshots.py (see its docstring). Development tool only.
// Configuration comes from SHOTS_* environment variables set by the Python launcher.
import { createRequire } from "node:module";
import { mkdirSync } from "node:fs";
import { join } from "node:path";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const env = process.env;
const base = env.SHOTS_BASE;
const out = env.SHOTS_OUT;
const password = env.SHOTS_PASSWORD;
const scale = Number(env.SHOTS_SCALE || "1");
const fullPage = env.SHOTS_FULL !== "0";
const list = (value, all) => (value ? value.split(",").filter(Boolean) : all);

const APP_PAGES = ["cockpit", "overview", "goal", "chains", "trading", "agents", "safety", "proposals", "report", "logs", "settings", "help"];
const pages = list(env.SHOTS_PAGES, ["start", "login", ...APP_PAGES]);
const themes = list(env.SHOTS_THEMES, ["light", "dark"]);
const SIZES = {
  desktop: { viewport: { width: 1440, height: 900 } },
  phone: { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true },
};
const sizes = list(env.SHOTS_SIZES, Object.keys(SIZES));

// Visible label on every image (D30): everything shown comes from the simulated market.
const LABEL = () => {
  const add = () => {
    if (document.getElementById("shots-label")) return;
    const el = document.createElement("div");
    el.id = "shots-label";
    el.textContent = "Simulierte Marktdaten – Demo";
    el.setAttribute("aria-hidden", "true");
    el.style.cssText =
      "position:absolute;z-index:2147483647;left:50%;top:6px;transform:translateX(-50%);pointer-events:none;" +
      "font:600 12px/1 system-ui,sans-serif;padding:6px 10px;border-radius:999px;background:#ffb454;color:#1a1300;" +
      "box-shadow:0 1px 4px rgba(0,0,0,.25)";
    document.body.appendChild(el);
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", add);
  else add();
};

const errors = [];
let count = 0;

async function shoot(page, name) {
  await page.waitForTimeout(400);
  await page.screenshot({ path: join(out, `${name}.png`), fullPage, animations: "disabled" });
  count += 1;
  // Horizontal overflow is a layout bug on every size.
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  if (overflow > 1) {
    // Name the widest offenders (innermost elements that stick out) to make the fix quick.
    const culprits = await page.evaluate(() => {
      const w = document.documentElement.clientWidth;
      const out = [];
      for (const el of document.querySelectorAll("body *")) {
        const r = el.getBoundingClientRect();
        if (r.right > w + 1 && r.width > 0 && ![...el.children].some((c) => c.getBoundingClientRect().right > w + 1)) {
          out.push(`${el.tagName.toLowerCase()}.${String(el.className).split(" ").slice(0, 4).join(".")} (${Math.round(r.right - w)}px)`);
        }
      }
      return out.slice(0, 3);
    });
    errors.push(`${name}: horizontal overflow ${overflow}px – ${culprits.join(", ")}`);
  }
}

async function run() {
  mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  for (const theme of themes) {
    for (const size of sizes) {
      for (const lang of ["de", "en"]) {
        const wanted = lang === "de" ? pages : pages.filter((p) => p === "cockpit");
        if (wanted.length === 0) continue;
        const context = await browser.newContext({ ...SIZES[size], colorScheme: theme, deviceScaleFactor: scale, locale: lang === "de" ? "de-DE" : "en-US" });
        await context.addInitScript(([l]) => {
          try {
            localStorage.setItem("tulipa.lang", l);
          } catch {
            /* ignore */
          }
        }, [lang]);
        await context.addInitScript(LABEL);
        const page = await context.newPage();
        page.on("console", (m) => m.type() === "error" && !m.text().includes("401") && errors.push(`${theme}/${size}/${lang}: ${m.text()}`));
        page.on("pageerror", (e) => errors.push(`${theme}/${size}/${lang}: ${e}`));
        const tag = (p) => `${p}-${lang}-${theme}-${size}`;
        if (wanted.includes("start")) {
          await page.goto(`${base}/`);
          await page.waitForTimeout(800);
          await shoot(page, tag("start"));
        }
        await page.goto(`${base}/login`);
        await page.waitForTimeout(600);
        if (wanted.includes("login")) await shoot(page, tag("login"));
        await page.fill('input[type="password"]', password);
        await page.keyboard.press("Enter");
        await page.waitForURL(/\/app/);
        for (const key of wanted.filter((p) => APP_PAGES.includes(p))) {
          await page.goto(`${base}/app/${key}`);
          await page.waitForTimeout(key === "cockpit" || key === "overview" ? 2500 : 1500);
          await shoot(page, tag(key));
        }
        await context.close();
      }
    }
  }
  await browser.close();
  console.log(`${count} Bilder geschrieben nach ${out}`);
  if (errors.length) {
    console.log("Auffälligkeiten / findings:");
    for (const e of errors) console.log(`  ${e}`);
  }
}

run().catch((e) => {
  console.error(e);
  process.exit(1);
});
