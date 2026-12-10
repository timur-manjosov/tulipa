import { useState } from "react";
import { useI18n } from "../i18n";
import { formatDateTime } from "../services/format";
import { useCatalog } from "../services/hooks";
import type { ActiveWarning, LightColor, SystemLight } from "../services/types";

/** Error/warning card: "What happened? – Is it bad? – What can I do?" + collapsible details. */
export function ErrorCard({ warning }: { warning: ActiveWarning }) {
  const { t, pick, lang } = useI18n();
  const entry = useCatalog()[warning.code];
  const tone =
    warning.severity === "critical"
      ? "border-danger/50 bg-danger/10"
      : warning.severity === "warning"
        ? "border-amber/50 bg-amber/10"
        : "border-info/40 bg-info/10";
  return (
    <article className={`rounded-2xl border p-4 ${tone}`}>
      <header className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-semibold">{entry ? pick(entry.title) : warning.code}</h3>
        <span className="text-xs text-muted">
          {warning.code} · {t("error.since")} {formatDateTime(warning.since, lang)}
        </span>
      </header>
      {entry && (
        <dl className="mt-3 grid gap-2 text-sm">
          <div>
            <dt className="text-xs font-semibold text-muted">{t("error.what")}</dt>
            <dd>{pick(entry.what)}</dd>
          </div>
          <div>
            <dt className="text-xs font-semibold text-muted">{t("error.serious")}</dt>
            <dd>{pick(entry.serious)}</dd>
          </div>
          <div>
            <dt className="text-xs font-semibold text-muted">{t("error.action")}</dt>
            <dd>{pick(entry.action)}</dd>
          </div>
        </dl>
      )}
      {(warning.details || warning.scope) && (
        <details className="mt-3 text-xs text-muted">
          <summary className="cursor-pointer select-none">{t("error.details")}</summary>
          <code className="mt-1 block break-all whitespace-pre-wrap">
            {[warning.scope, warning.details].filter(Boolean).join(": ")}
          </code>
        </details>
      )}
    </article>
  );
}

const LIGHT_DOT: Record<LightColor, string> = {
  green: "bg-success ring-success/30",
  yellow: "bg-amber ring-amber/30",
  red: "bg-danger ring-danger/30",
  blue: "bg-info ring-info/30",
};

export function StatusLight({ system, large = false }: { system: SystemLight; large?: boolean }) {
  const { t, pick } = useI18n();
  const pulse = system.color === "blue" ? "motion-safe:animate-pulse" : "";
  return (
    <div className="flex items-start gap-3" role="status">
      <span
        className={`mt-0.5 inline-block shrink-0 rounded-full ring-4 ${LIGHT_DOT[system.color]} ${pulse} ${large ? "h-5 w-5" : "h-3 w-3"}`}
        aria-hidden="true"
      />
      <div>
        <div className={`font-semibold ${large ? "text-base" : "text-sm"}`}>
          {t("status.title")}: {t(`status.${system.color}`)}
        </div>
        <div className="text-sm text-muted">{pick(system.reason)}</div>
      </div>
    </div>
  );
}

/** C5: one main message, everything else behind "show N more". */
export function MessageStack({ system }: { system: SystemLight }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const others = system.others ?? [];
  if (others.length === 0) return null;
  const serious = others.filter((w) => w.severity !== "info").length;
  return (
    <div className="mt-3">
      <button
        type="button"
        className="text-sm text-accent underline-offset-2 hover:underline"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
      >
        {open ? t("status.hideOthers") : others.length === 1 ? t("status.showOther") : t("status.showOthers", { n: others.length })}
        {!open && serious > 0 && <span className="ml-1 text-amber">({t("status.serious", { n: serious })})</span>}
      </button>
      {open && (
        <div className="mt-3 grid gap-3">
          {others.map((w) => (
            <ErrorCard key={`${w.code}-${w.scope}`} warning={w} />
          ))}
        </div>
      )}
    </div>
  );
}
