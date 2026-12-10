#!/usr/bin/env node
// WCAG 2.2 contrast check for the design tokens in src/design/tokens.css – both themes.
// Text pairs need ≥ 4.5:1, UI components / focus ring ≥ 3:1 (SC 1.4.3, 1.4.11).
// Exit code 1 if any pair fails. `--markdown` prints the table for docs/DESIGN.md.
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const css = readFileSync(join(here, "..", "src", "design", "tokens.css"), "utf8");

/** Top-level declarations of the first :root block. */
function parseTokens(text) {
  const start = text.indexOf(":root {");
  let depth = 0;
  let end = start;
  for (let i = text.indexOf("{", start); i < text.length; i++) {
    if (text[i] === "{") depth++;
    if (text[i] === "}" && --depth === 0) {
      end = i;
      break;
    }
  }
  const body = text.slice(start, end).replace(/\/\*[\s\S]*?\*\//g, "");
  const tokens = {};
  for (const m of body.matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)) tokens[m[1]] = m[2].trim();
  return tokens;
}

/** Split "a, b" at the top-level comma. */
function splitTop(value) {
  let depth = 0;
  for (let i = 0; i < value.length; i++) {
    if (value[i] === "(") depth++;
    if (value[i] === ")") depth--;
    if (value[i] === "," && depth === 0) return [value.slice(0, i).trim(), value.slice(i + 1).trim()];
  }
  return [value, value];
}

function resolve(tokens, name, theme) {
  let value = tokens[name];
  if (value === undefined) throw new Error(`unknown token ${name}`);
  for (let i = 0; i < 10; i++) {
    const ld = value.match(/^light-dark\(([\s\S]*)\)$/);
    if (ld) value = splitTop(ld[1])[theme === "light" ? 0 : 1];
    const ref = value.match(/^var\((--[\w-]+)\)$/);
    if (!ref) break;
    value = tokens[ref[1]];
  }
  return value;
}

function oklchToLinearRgb(value) {
  const m = value.match(/^oklch\(\s*([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*(?:\/\s*([\d.]+))?\s*\)$/);
  if (!m) throw new Error(`not an opaque oklch colour: ${value}`);
  if (m[4] !== undefined && Number(m[4]) < 1) throw new Error(`translucent colour in a contrast pair: ${value}`);
  const [L, C, H] = [Number(m[1]), Number(m[2]), (Number(m[3]) * Math.PI) / 180];
  const a = C * Math.cos(H);
  const b = C * Math.sin(H);
  const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const mm = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
  const clamp = (x) => Math.min(1, Math.max(0, x));
  return [
    clamp(4.0767416621 * l - 3.3077115913 * mm + 0.2309699292 * s),
    clamp(-1.2684380046 * l + 2.6097574011 * mm - 0.3413193965 * s),
    clamp(-0.0041960863 * l - 0.7034186147 * mm + 1.707614701 * s),
  ];
}

const luminance = (value) => {
  const [r, g, b] = oklchToLinearRgb(value);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const ratio = (a, b) => {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
};

const SURFACES = ["--bg", "--surface-1", "--surface-2", "--surface-3"];
const TEXT = 4.5;
const UI = 3;
const pairs = [];
const add = (fg, bgs, min, use) => bgs.forEach((bg) => pairs.push({ fg, bg, min, use }));

add("--on-surface", SURFACES, TEXT, "Text");
add("--on-surface-muted", SURFACES, TEXT, "Nebentext");
add("--accent", ["--bg", "--surface-1", "--surface-2"], TEXT, "Link/Akzent-Text");
for (const tone of ["--gain", "--loss", "--warn", "--info"]) add(tone, ["--bg", "--surface-1", "--surface-2"], TEXT, "Status-Text");
for (const tone of ["accent", "gain", "loss", "warn", "info"]) add(`--on-${tone}-container`, [`--${tone}-container`], TEXT, "Chip/Hinweis");
add("--on-primary", ["--primary"], TEXT, "Schaltfläche");
add("--on-loss-fill", ["--loss-fill"], TEXT, "Not-Aus-Beschriftung");
add("--focus", ["--bg", "--surface-1", "--surface-2"], UI, "Fokusring");
add("--line-strong", ["--surface-1", "--surface-2"], UI, "Eingabe-Rahmen");
add("--primary", ["--surface-1", "--surface-2", "--surface-3"], UI, "Aktiver Reiter (Zustand)");
for (const chain of ["--chain-solana", "--chain-ethereum", "--chain-base"]) add(chain, ["--surface-1", "--surface-2"], UI, "Chain-Punkt");
for (const stop of ["--aurora-1", "--aurora-2", "--aurora-3", "--aurora-4"]) add(stop, ["--bg", "--surface-1", "--surface-2"], UI, "Verlauf (Balken/Ring, Display-Text)");

const tokens = parseTokens(css);
// White text on every stop of the primary gradient.
const gradientStops = [...(tokens["--gradient-primary"] ?? "").matchAll(/oklch\([^)]*\)/g)].map((m) => m[0]);
const rows = [];
let failed = 0;
for (const theme of ["light", "dark"]) {
  for (const { fg, bg, min, use } of pairs) {
    const value = ratio(resolve(tokens, fg, theme), resolve(tokens, bg, theme));
    const ok = value >= min;
    if (!ok) failed++;
    rows.push({ theme, fg, bg, value, min, ok, use });
  }
  gradientStops.forEach((stop, i) => {
    const value = ratio(resolve(tokens, "--on-gradient", theme), stop);
    const ok = value >= TEXT;
    if (!ok) failed++;
    rows.push({ theme, fg: "--on-gradient", bg: `--gradient-primary[${i}]`, value, min: TEXT, ok, use: "Hauptaktion" });
  });
}

if (process.argv.includes("--markdown")) {
  // One row per pair, light and dark side by side.
  const byPair = new Map();
  for (const r of rows) {
    const key = `${r.fg}|${r.bg}`;
    const entry = byPair.get(key) ?? { ...r, light: null, dark: null };
    entry[r.theme] = r;
    byPair.set(key, entry);
  }
  const cell = (r) => (r ? `${r.value.toFixed(2)}:1 ${r.ok ? "✓" : "✗"}` : "–");
  console.log("| Vordergrund | Hintergrund | Verwendung | Soll | Hell | Dunkel |");
  console.log("|---|---|---|---:|---:|---:|");
  for (const e of byPair.values()) console.log(`| \`${e.fg}\` | \`${e.bg}\` | ${e.use} | ${e.min}:1 | ${cell(e.light)} | ${cell(e.dark)} |`);
} else {
  for (const r of rows.filter((x) => !x.ok || process.argv.includes("--all"))) {
    console.log(`${r.ok ? "ok  " : "FAIL"} ${r.theme.padEnd(5)} ${r.fg} on ${r.bg}: ${r.value.toFixed(2)} (min ${r.min})`);
  }
  const min = Math.min(...rows.map((r) => r.value / r.min));
  console.log(`Kontrast: ${rows.length - failed}/${rows.length} Paare bestanden (knappstes Verhältnis ${min.toFixed(2)}× des Solls).`);
}
process.exit(failed ? 1 : 0);
