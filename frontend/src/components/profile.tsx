/**
 * v1.2 "Mein Testlauf" + "Risikoprofil": the user's own settings with a live, mathematical
 * assessment. Nothing here forbids a value – the server validates and assesses; a severe
 * note (■) only needs an explicit tick. Paper trading only: no setting touches real money.
 */
import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useI18n, type Lang } from "../i18n";
import { api, ApiError } from "../services/api";
import { eurText, formatDateTime, formatEur, formatNumber, formatPct, formatSignedEur, pnlClass, toNumber } from "../services/format";
import { useApi } from "../services/hooks";
import type {
  Assessment,
  Consequences,
  Finding,
  NewRunResponse,
  ProfileData,
  ProfileErrorBody,
  ProfileUpdateResponse,
  ProfileValues,
  SettingSpec,
  Severity,
} from "../services/types";
import { ErrorCard } from "./status";
import { Icon } from "./icons";
import { Badge, Button, Card, Info, Tabs, inputClass, useModalFocus } from "./ui";

export const CHECK_DEBOUNCE_MS = 300;
const RUN_KEYS = ["goal_net_eur", "goal_days", "test_phase_days"] as const;
const RISK_KEYS = ["max_risk_per_trade_pct", "max_position_pct", "daily_loss_limit_pct", "max_open_positions", "min_reward_risk", "reentry_cooldown_hours"] as const;
const PRESETS = ["vorsichtig", "standard", "mutig", "custom"] as const;
type PresetTab = (typeof PRESETS)[number];
const GLOSSARY: Record<string, string> = {
  max_risk_per_trade_pct: "risk_per_trade",
  max_position_pct: "position_size",
  daily_loss_limit_pct: "daily_limit",
  min_reward_risk: "reward_risk",
};

// ------------------------------------------------------------------------- helpers
function plainNumber(value: string, lang: Lang, maxDigits = 4): string {
  const n = toNumber(value);
  if (n === null) return value;
  return new Intl.NumberFormat(lang === "de" ? "de-DE" : "en-GB", { maximumFractionDigits: maxDigits }).format(n);
}

/** A stored value as a person reads it: "100 €", "0,25 %", "2 : 1", "solana, base". */
export function formatSetting(spec: SettingSpec | undefined, value: string | null, lang: Lang): string {
  if (value === null || value === undefined) return "–";
  if (!spec) return value;
  const unit = lang === "de" ? spec.unit.de : spec.unit.en;
  switch (spec.kind) {
    case "money":
      return eurText(value, lang);
    case "set":
      return value.split(",").filter(Boolean).join(", ");
    default:
      return unit ? `${plainNumber(value, lang)} ${unit}` : plainNumber(value, lang);
  }
}

/** "1.000 € netto pro Monat" / "… in 14 Tagen" / "kein Ziel". */
export function goalText(t: (key: string, vars?: Record<string, string | number>) => string, lang: Lang, goal: string, days: string | number): string {
  if ((toNumber(goal) ?? 0) <= 0) return t("profile.goalNone");
  const target = eurText(goal, lang);
  return Number(days) === 30 ? t("profile.goalMonth", { target }) : t("profile.goalDaysText", { target, days });
}

function sameNumberish(a: string | undefined, b: string | undefined): boolean {
  if (a === b) return true;
  const x = toNumber(a?.replace(",", "."));
  const y = toNumber(b?.replace(",", "."));
  return x !== null && x === y;
}

export function presetOf(values: ProfileValues, presets: ProfileData["presets"]): PresetTab {
  for (const name of ["vorsichtig", "standard", "mutig"] as const) {
    const rules = presets[name]?.values;
    if (rules && Object.entries(rules).every(([k, v]) => sameNumberish(values[k], v))) return name;
  }
  return "custom";
}

function changedValues(draft: ProfileValues, saved: ProfileValues): ProfileValues {
  const out: ProfileValues = {};
  for (const [k, v] of Object.entries(draft)) {
    if (k === "start_capital_eur") continue; // only with a new test run
    const clean = v.trim();
    if (!sameNumberish(clean, saved[k]) && clean !== saved[k]) out[k] = clean;
  }
  return out;
}

function errorBody(err: unknown): ProfileErrorBody | null {
  if (err instanceof ApiError && err.body && typeof err.body === "object" && "code" in err.body) return err.body as ProfileErrorBody;
  return null;
}

// ------------------------------------------------------------------- live check
interface CheckState {
  assessment: Assessment | null;
  checking: boolean;
  error: ProfileErrorBody | "offline" | null;
}

/** Debounced (300 ms) server check of candidate values. Stateless on the server. */
export function useProfileCheck(values: ProfileValues | null, tradesPerDay: string): CheckState {
  const [state, setState] = useState<CheckState>({ assessment: null, checking: false, error: null });
  const body = values ? JSON.stringify({ values, trades_per_day: tradesPerDay.trim().replace(",", ".") }) : null;
  useEffect(() => {
    if (body === null) return;
    let alive = true;
    const timer = window.setTimeout(() => {
      setState((s) => ({ ...s, checking: true }));
      api
        .post<Assessment>("/api/profile/check", JSON.parse(body) as unknown)
        .then((assessment) => alive && setState({ assessment, checking: false, error: null }))
        .catch((err: unknown) => alive && setState((s) => ({ assessment: s.assessment, checking: false, error: errorBody(err) ?? "offline" })));
    }, CHECK_DEBOUNCE_MS);
    return () => {
      alive = false;
      window.clearTimeout(timer);
    };
  }, [body]);
  return state;
}

// ---------------------------------------------------------------- presentation
const SEVERITY_TONE: Record<Severity, string> = {
  ok: "bg-gain-container text-on-gain-container",
  info: "bg-info-container text-on-info-container",
  warn: "bg-warn-container text-on-warn-container",
  severe: "bg-loss-container text-on-loss-container",
};

export function FindingCard({ finding, onApply }: { finding: Finding; onApply?: (suggestion: Record<string, string>) => void }) {
  const { t, pick } = useI18n();
  const suggestion = finding.suggestion;
  return (
    <article className={`rounded-md p-3.5 text-sm ${SEVERITY_TONE[finding.severity]}`} data-code={finding.code}>
      <h4 className="flex items-start gap-2 font-semibold">
        <span aria-hidden="true">{finding.symbol}</span>
        <span>
          {pick(finding.title)} <span className="sr-only">({t(`profile.severity.${finding.severity}`)})</span>
        </span>
      </h4>
      <div className="mt-1 space-y-0.5 leading-relaxed">
        {pick(finding.text)
          .split("\n")
          .map((line, i) => (
            <p key={i}>{line}</p>
          ))}
      </div>
      {suggestion && onApply && (
        <Button variant="outlined" className="mt-2 border-current" onClick={() => onApply(suggestion)}>
          {t("profile.applySuggestion")}
        </Button>
      )}
    </article>
  );
}

function FindingList({ assessment, checking, onApply }: { assessment: Assessment | null; checking: boolean; onApply?: (s: Record<string, string>) => void }) {
  const { t } = useI18n();
  const findings = assessment?.findings ?? [];
  const summary = assessment ? t("profile.summary", { n: findings.length, level: t(`profile.severity.${assessment.max_severity}`) }) : "";
  return (
    <div className="space-y-2" aria-busy={checking}>
      <p className="sr-only" aria-live="polite">
        {checking ? t("profile.checking") : summary}
      </p>
      {checking && !assessment && <p className="text-sm text-muted">{t("profile.checking")}</p>}
      {findings.map((f) => (
        <FindingCard key={`${f.code}-${String(f.params?.chain ?? "")}`} finding={f} onApply={onApply} />
      ))}
    </div>
  );
}

export function ConsequenceList({ c, capital }: { c: Consequences; capital: string }) {
  const { t, lang } = useI18n();
  // Real share of the position (the risk budget can bind below the position cap).
  const cap = toNumber(capital.replace(",", "."));
  const pos = toNumber(c.position_eur);
  const share = cap && pos !== null ? String((pos / cap) * 100) : null;
  return (
    <ul className="space-y-1 text-sm">
      <li>{t("profile.conseqPosition", { eur: formatEur(c.position_eur, lang), pct: share === null ? "–" : `${plainNumber(share, lang, 2)} %` })}</li>
      <li>{t("profile.conseqStop", { eur: formatEur(c.loss_at_stop_eur, lang) })}</li>
      <li>{t("profile.conseqDaily", { eur: formatEur(c.daily_stop_eur, lang), n: formatNumber(c.misses_until_daily_stop, lang, 1) })}</li>
      <li>{t("profile.conseqOpen", { n: c.max_open_positions, pct: formatPct(c.capital_in_use_pct, lang, 0) })}</li>
      <li className="text-muted">{t("profile.conseqMin", { eur: formatEur(c.min_capital_eur, lang) })}</li>
    </ul>
  );
}

function SettingField({ spec, value, onChange }: { spec: SettingSpec; value: string; onChange: (v: string) => void }) {
  const { pick } = useI18n();
  const id = `setting-${spec.key}`;
  const unit = pick(spec.unit);
  const term = GLOSSARY[spec.key];
  return (
    <div>
      <div className="flex items-center gap-1">
        <label className="text-sm font-medium" htmlFor={id}>
          {pick(spec.title)} {unit && <span className="text-muted">({unit})</span>}
        </label>
        {term && <Info term={term} />}
      </div>
      <input id={id} className={inputClass} inputMode="decimal" autoComplete="off" value={value} onChange={(e) => onChange(e.target.value)} aria-describedby={`${id}-help`} />
      <p id={`${id}-help`} className="mt-1 text-xs text-muted">
        {pick(spec.help)}
      </p>
    </div>
  );
}

function SevereCheckbox({ checked, onChange }: { checked: boolean; onChange: (v: boolean) => void }) {
  const { t } = useI18n();
  return (
    <label className="flex min-h-11 cursor-pointer items-start gap-3 rounded-md bg-loss-container p-3 text-sm text-on-loss-container">
      <input type="checkbox" className="mt-0.5 h-5 w-5 shrink-0 accent-[var(--loss-fill)]" checked={checked} onChange={(e) => onChange(e.target.checked)} />
      <span>{t("profile.severeConfirm")}</span>
    </label>
  );
}

function ProfileError({ error }: { error: ProfileErrorBody }) {
  const { pick } = useI18n();
  const severity = error.code === "TUL-703" ? "info" : "warning";
  return <ErrorCard warning={{ code: error.code, scope: error.key, since: new Date().toISOString(), details: pick(error.message), severity }} />;
}

// ------------------------------------------------------------------ new test run
function NewRunDialog({
  data,
  draft,
  tradesPerDay,
  initialCapital,
  onClose,
  onDone,
}: {
  data: ProfileData;
  draft: ProfileValues;
  tradesPerDay: string;
  initialCapital: string;
  onClose: () => void;
  onDone: (scheduled: boolean) => void;
}) {
  const { t, lang } = useI18n();
  const [capital, setCapital] = useState(initialCapital);
  const [accepted, setAccepted] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ProfileErrorBody | null>(null);
  const candidate = useMemo<ProfileValues>(() => ({ ...draft, start_capital_eur: capital.trim() }), [draft, capital]);
  const check = useProfileCheck(candidate, tradesPerDay);
  const needsTick = Boolean(check.assessment?.needs_confirmation);

  const panel = useRef<HTMLDivElement>(null);
  useModalFocus(panel, true, onClose, "#newrun-capital");

  const start = async () => {
    setBusy(true);
    setError(null);
    try {
      const values = { ...changedValues(draft, data.values), start_capital_eur: capital.trim() };
      const result = await api.post<NewRunResponse>("/api/profile/newrun", { values, confirm: true, accept_warnings: accepted });
      onDone(result.restart_scheduled);
    } catch (err) {
      setError(errorBody(err) ?? { code: "TUL-705", key: "", message: { de: t("app.loadError"), en: t("app.loadError") } });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fade-enter fixed inset-0 z-50 flex items-end justify-center bg-black/45 sm:items-center sm:p-4">
      <div
        ref={panel}
        role="dialog"
        aria-modal="true"
        aria-labelledby="newrun-title"
        className="sheet-enter pb-safe max-h-[90dvh] w-full max-w-lg overflow-y-auto rounded-t-xl bg-surface p-5 shadow-3 sm:rounded-xl sm:p-6"
      >
        <h2 id="newrun-title" className="text-title font-semibold">
          {t("profile.newrunTitle")}
        </h2>
        <p className="mt-2 text-sm text-muted">{t("profile.newrunIntro")}</p>
        <label className="mt-4 block text-sm font-medium" htmlFor="newrun-capital">
          {t("profile.newrunCapital")} (€)
        </label>
        <input id="newrun-capital" className={inputClass} inputMode="decimal" autoComplete="off" value={capital} onChange={(e) => setCapital(e.target.value)} />
        <p className="mt-1 text-xs text-muted">
          {t("profile.capital")}: {eurText(data.values.start_capital_eur ?? "", lang)} → {eurText(capital.replace(",", "."), lang)}
        </p>
        <div className="mt-4 space-y-3">
          {check.error && check.error !== "offline" && <ProfileError error={check.error} />}
          {check.assessment && <ConsequenceList c={check.assessment.consequences} capital={candidate.start_capital_eur ?? ""} />}
          <FindingList assessment={check.assessment} checking={check.checking} />
          {needsTick && <SevereCheckbox checked={accepted} onChange={setAccepted} />}
          {error && <ProfileError error={error} />}
        </div>
        <div className="mt-5 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
          <Button variant="ghost" onClick={onClose}>
            {t("app.cancel")}
          </Button>
          <Button variant="danger" onClick={() => void start()} disabled={busy || !capital.trim() || Boolean(check.error) || (needsTick && !accepted)}>
            {t("profile.newrunStart")}
          </Button>
        </div>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------- the editor
type Notice = { tone: "success" | "danger" | "info"; text: string } | { error: ProfileErrorBody };

function ProfileEditor({ data, reload, notice, setNotice }: { data: ProfileData; reload: () => void; notice: Notice | null; setNotice: (n: Notice | null) => void }) {
  const { t, pick, lang } = useI18n();
  const specs = useMemo(() => Object.fromEntries(data.specs.map((s) => [s.key, s])), [data.specs]);
  const [draft, setDraft] = useState<ProfileValues>(data.values);
  const [tpd, setTpd] = useState(data.assessment.assumptions.trades_per_day);
  const [customOpen, setCustomOpen] = useState(presetOf(data.values, data.presets) === "custom");
  const [accepted, setAccepted] = useState(false);
  const [busy, setBusy] = useState(false);
  const [newrun, setNewrun] = useState<string | null>(null);

  const changes = changedValues(draft, data.values);
  const dirty = Object.keys(changes).length > 0;
  const check = useProfileCheck(draft, tpd);
  const assessment = check.assessment ?? (dirty ? null : data.assessment);
  const needsTick = Boolean(assessment?.needs_confirmation);
  const tab = presetOf(draft, data.presets);

  const set = (key: string, value: string) => {
    setDraft((d) => ({ ...d, [key]: value }));
    setNotice(null);
  };
  const apply = (suggestion: Record<string, string>) => {
    const { start_capital_eur: capital, ...rest } = suggestion;
    if (Object.keys(rest).length) setDraft((d) => ({ ...d, ...rest }));
    if (capital) setNewrun(capital);
  };
  const choosePreset = (name: PresetTab) => {
    if (name === "custom") return setCustomOpen(true);
    const rules = data.presets[name]?.values;
    if (rules) setDraft((d) => ({ ...d, ...rules }));
  };

  const save = async () => {
    setBusy(true);
    setNotice(null);
    try {
      const result = await api.put<ProfileUpdateResponse>("/api/profile", { values: changes, accept_warnings: accepted });
      if (result.restart_hint) {
        setNotice({ error: { code: result.restart_hint, key: "chains", message: { de: t("profile.chainsHint"), en: t("profile.chainsHint") } } });
      } else {
        const key = result.restart_scheduled ? "profile.savedRestart" : dirty ? "profile.saved" : "profile.confirmed";
        setNotice({ tone: "success", text: t(key) });
      }
      setAccepted(false);
      reload();
    } catch (err) {
      const body = errorBody(err);
      if (body?.code === "CONFIRM") setNotice({ tone: "danger", text: t("profile.severeNeeded") });
      else setNotice(body ? { error: body } : { tone: "danger", text: t("app.loadError") });
    } finally {
      setBusy(false);
    }
  };

  const consequences = assessment?.consequences ?? data.presets[tab]?.consequences ?? data.assessment.consequences;
  const chainSpec = specs.chains;
  const chosenChains = (draft.chains ?? "").split(",").filter(Boolean);
  const toggleChain = (chain: string, on: boolean) => {
    const next = chainSpec?.choices.filter((c) => (c === chain ? on : chosenChains.includes(c))) ?? [];
    set("chains", next.join(","));
  };

  return (
    <>
      <Card title={t("profile.runTitle")} className="scroll-mt-20">
        <p className="text-sm text-muted">{t("profile.runIntro")}</p>
        <div className="mt-4 flex flex-col gap-3 rounded-md bg-surface2 p-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="text-xs text-muted">{t("profile.capital")}</div>
            <div className="tabular text-headline font-semibold">{eurText(data.values.start_capital_eur ?? "", lang)}</div>
            <div className="text-xs text-muted">
              {t("profile.runSince")} {formatDateTime(data.meta.run_started_at, lang)}
            </div>
          </div>
          <Button variant="tonal" onClick={() => setNewrun(data.values.start_capital_eur ?? "")} disabled={data.pending_newrun}>
            {t("profile.newrun")}
          </Button>
        </div>
        <p className="mt-2 text-xs text-muted">{t("profile.capitalHint")}</p>
        {data.pending_newrun && (
          <p className="mt-2 flex items-start gap-2 rounded-md bg-info-container p-3 text-sm text-on-info-container" role="status">
            <Icon name="info" className="mt-0.5 h-4 w-4 shrink-0" />
            {t("profile.pending")}
          </p>
        )}
        <div className="mt-4 grid gap-4 sm:grid-cols-3">
          {RUN_KEYS.map((key) => (specs[key] ? <SettingField key={key} spec={specs[key]} value={draft[key] ?? ""} onChange={(v) => set(key, v)} /> : null))}
        </div>
      </Card>

      <Card title={t("profile.riskTitle")}>
        <p className="text-sm text-muted">{t("profile.riskIntro")}</p>
        <div className="mt-4 overflow-x-auto">
          <Tabs
            value={tab}
            options={PRESETS}
            onChange={choosePreset}
            label={t("profile.presetsLabel")}
            render={(name) => (
              <span className="inline-flex flex-col items-center px-1 py-0.5 sm:flex-row sm:gap-1">
                {t(`profile.preset.${name}`)}
                {name !== "custom" && data.presets[name] && <span className="font-normal opacity-80">{formatEur(data.presets[name]?.consequences.position_eur, lang)}</span>}
              </span>
            )}
          />
        </div>
        <div className="mt-4">
          <ConsequenceList c={consequences} capital={draft.start_capital_eur ?? ""} />
        </div>
        <details className="group mt-4 rounded-md bg-surface2 px-4 py-1 open:pb-4" open={customOpen} onToggle={(e) => setCustomOpen((e.target as HTMLDetailsElement).open)}>
          <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-3 text-sm font-semibold select-none [&::-webkit-details-marker]:hidden">
            {t("profile.customTitle")}
            <Icon name="chevronDown" className="h-4 w-4 shrink-0 text-muted transition-transform duration-200 group-open:rotate-180 motion-reduce:transition-none" />
          </summary>
          <p className="mt-2 text-xs text-muted">{t("profile.customHint")}</p>
          <div className="mt-3 grid gap-4 sm:grid-cols-2">
            {RISK_KEYS.map((key) => (specs[key] ? <SettingField key={key} spec={specs[key]} value={draft[key] ?? ""} onChange={(v) => set(key, v)} /> : null))}
          </div>
          {chainSpec && (
            <fieldset className="mt-4">
              <legend className="text-sm font-medium">
                {t("profile.chains")} <span className="text-xs font-normal text-muted">({t("profile.afterRestart")})</span>
              </legend>
              <div className="mt-2 flex flex-wrap gap-3">
                {chainSpec.choices.map((chain) => (
                  <label key={chain} className="flex min-h-11 cursor-pointer items-center gap-2.5 rounded-full bg-surface px-4 text-sm capitalize">
                    <input type="checkbox" className="h-5 w-5 accent-[var(--primary)]" checked={chosenChains.includes(chain)} onChange={(e) => toggleChain(chain, e.target.checked)} />
                    {chain}
                  </label>
                ))}
              </div>
              <p className="mt-1 text-xs text-muted">{t("profile.chainsHint")}</p>
            </fieldset>
          )}
        </details>
      </Card>

      <Card
        title={t("profile.checkTitle")}
        action={
          assessment && (
            <Badge tone={assessment.max_severity === "severe" ? "danger" : assessment.max_severity === "warn" ? "amber" : assessment.max_severity === "info" ? "info" : "success"}>
              {t(`profile.severity.${assessment.max_severity}`)}
            </Badge>
          )
        }
      >
        <p className="text-sm text-muted">{t("profile.checkIntro")}</p>
        <div className="mt-3 max-w-xs">
          <label className="text-sm font-medium" htmlFor="profile-tpd">
            {t("profile.tpd")}
          </label>
          <input id="profile-tpd" className={inputClass} inputMode="decimal" value={tpd} onChange={(e) => setTpd(e.target.value)} />
          <p className="mt-1 text-xs text-muted">{t("profile.tpdHint")}</p>
        </div>
        {assessment?.measured && (
          <p className="mt-2 text-xs text-muted">
            {t("profile.tpdMeasured", { tpd: plainNumber(assessment.measured.trades_per_day, lang, 1), hit: formatPct(Number(assessment.measured.hit_rate) * 100, lang, 1) })}
          </p>
        )}
        {assessment && !assessment.fees_checked && <p className="mt-2 text-xs text-muted">{t("profile.feesUnchecked")}</p>}
        <div className="mt-4 space-y-3">
          {check.error === "offline" && <p className="text-sm text-muted">{t("profile.checkError")}</p>}
          {check.error && check.error !== "offline" && <ProfileError error={check.error} />}
          <FindingList assessment={assessment} checking={check.checking} onApply={apply} />
          {needsTick && <SevereCheckbox checked={accepted} onChange={setAccepted} />}
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-2">
          <Button onClick={() => void save()} disabled={busy || Boolean(check.error && check.error !== "offline") || (needsTick && !accepted) || (!dirty && data.meta.confirmed)}>
            {dirty || data.meta.confirmed ? t("profile.save") : t("profile.confirm")}
          </Button>
          {dirty && (
            <>
              <Button variant="outlined" onClick={() => setDraft(data.values)}>
                {t("profile.reset")}
              </Button>
              <span className="inline-flex items-center gap-1.5 text-xs font-medium text-warn">
                <Icon name="warning" className="h-4 w-4" />
                {t("profile.unsaved")}
              </span>
            </>
          )}
        </div>
        {notice && (
          <div className="mt-3" role="status">
            {"error" in notice ? (
              <ProfileError error={notice.error} />
            ) : (
              <p className={`text-sm ${notice.tone === "success" ? "text-gain" : notice.tone === "danger" ? "text-loss" : "text-info"}`}>{notice.text}</p>
            )}
          </div>
        )}
        <p className="mt-4 text-xs text-muted">{t("profile.paperOnly")}</p>
      </Card>

      <Card title={t("profile.historyTitle")}>
        {data.history.length === 0 ? (
          <p className="text-sm text-muted">{t("profile.historyEmpty")}</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-muted">
                  <th className="pb-2">{t("profile.when")}</th>
                  <th className="pb-2">{t("profile.setting")}</th>
                  <th className="pb-2 text-right">{t("profile.from")}</th>
                  <th className="pb-2 text-right">{t("profile.to")}</th>
                  <th className="pb-2 pl-4">{t("profile.source")}</th>
                </tr>
              </thead>
              <tbody>
                {data.history.map((row) => (
                  <tr key={row.id} className="border-t border-line">
                    <td className="py-2 whitespace-nowrap">{formatDateTime(row.ts, lang)}</td>
                    <td className="py-2">{pick(specs[row.key]?.title) || row.key}</td>
                    <td className="tabular py-2 text-right text-muted">{formatSetting(specs[row.key], row.old, lang)}</td>
                    <td className="tabular py-2 text-right">{formatSetting(specs[row.key], row.new, lang)}</td>
                    <td className="py-2 pl-4">{t(`profile.sources.${row.source}`)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {data.archived_runs.length > 0 && (
          <>
            <h3 className="mt-5 mb-2 text-sm font-semibold">{t("profile.archiveTitle")}</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-left text-muted">
                    <th className="pb-2">{t("profile.archiveStart")}</th>
                    <th className="pb-2">{t("profile.archiveEnd")}</th>
                    <th className="pb-2 text-right">{t("profile.archiveCapital")}</th>
                    <th className="pb-2 text-right">{t("profile.archiveNet")}</th>
                    <th className="pb-2 text-right">{t("profile.archiveTrades")}</th>
                  </tr>
                </thead>
                <tbody>
                  {data.archived_runs.map((run) => (
                    <tr key={run.id} className="border-t border-line">
                      <td className="py-2 whitespace-nowrap">{formatDateTime(run.started_at, lang)}</td>
                      <td className="py-2 whitespace-nowrap">{formatDateTime(run.ended_at, lang)}</td>
                      <td className="tabular py-2 text-right">{eurText(run.start_capital_eur, lang)}</td>
                      <td className={`tabular py-2 text-right ${pnlClass(run.net_pnl_eur)}`}>{formatSignedEur(run.net_pnl_eur, lang)}</td>
                      <td className="tabular py-2 text-right">{run.trades}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </Card>

      {newrun !== null && (
        <NewRunDialog
          data={data}
          draft={draft}
          tradesPerDay={tpd}
          initialCapital={newrun}
          onClose={() => setNewrun(null)}
          onDone={(scheduled) => {
            setNewrun(null);
            setNotice({ tone: "info", text: t(scheduled ? "profile.newrunDone" : "profile.newrunManual") });
            reload();
          }}
        />
      )}
    </>
  );
}

/** Settings sections. Re-mounts the editor when the saved profile changes (rev). */
export function ProfileSettings() {
  const { data, reload } = useApi<ProfileData>("/api/profile", { refreshMs: 300_000 });
  const [notice, setNotice] = useState<Notice | null>(null);
  const loaded = data !== null;
  useEffect(() => {
    if (loaded && window.location.hash === "#profile") document.getElementById("profile")?.scrollIntoView();
  }, [loaded]);
  if (!data) return null;
  return (
    <section id="profile" className="scroll-mt-20 space-y-5">
      <ProfileEditor key={`${data.meta.rev}-${data.pending_newrun}`} data={data} reload={reload} notice={notice} setNotice={setNotice} />
    </section>
  );
}

/** Cockpit hint while the (seeded or wizard) profile has not been looked at yet. */
export function ProfileReminder() {
  const { t, lang } = useI18n();
  const { data } = useApi<ProfileData>("/api/profile", { refreshMs: 300_000 });
  if (!data || data.meta.confirmed) return null;
  const v = data.values;
  return (
    <section className="flex flex-col gap-4 rounded-lg bg-accent-container p-4 text-on-accent-container sm:flex-row sm:items-center sm:p-5">
      <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-surface text-accent" aria-hidden="true">
        <Icon name="info" className="h-5 w-5" />
      </span>
      <div className="min-w-0 flex-1">
        <h2 className="font-semibold">{t("profile.cockpitTitle")}</h2>
        <p className="mt-1 text-sm">
          {t("profile.cockpitText", { capital: eurText(v.start_capital_eur ?? "", lang), goal: goalText(t, lang, v.goal_net_eur ?? "0", v.goal_days ?? "30") })}
        </p>
      </div>
      <Link
        to="/app/settings#profile"
        className="inline-flex min-h-11 shrink-0 items-center gap-1.5 self-start rounded-full bg-primary px-5 text-sm font-semibold text-on-primary transition-[filter] hover:brightness-110 sm:self-center"
      >
        {t("profile.cockpitOpen")}
        <Icon name="chevronRight" className="h-4 w-4" />
      </Link>
    </section>
  );
}
