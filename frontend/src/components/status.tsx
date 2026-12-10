import { useState } from "react";
import { useI18n } from "../i18n";
import { formatDateTime } from "../services/format";
import { useCatalog } from "../services/hooks";
import type { ActiveWarning, LightColor, SystemLight } from "../services/types";
import { Icon, type IconName } from "./icons";

/** Error/warning card: "What happened? – Is it bad? – What can I do?" + collapsible details. */
export function ErrorCard({ warning }: { warning: ActiveWarning }) {
  const { t, pick, lang } = useI18n();
  const entry = useCatalog()[warning.code];
  const tone =
    warning.severity === "critical"
      ? "bg-loss-container text-on-loss-container"
      : warning.severity === "warning"
        ? "bg-warn-container text-on-warn-container"
        : "bg-info-container text-on-info-container";
  const icon: IconName = warning.severity === "critical" ? "alert" : warning.severity === "warning" ? "warning" : "info";
  return (
    <article className={`rounded-md p-4 ${tone}`}>
      <header className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="inline-flex items-center gap-2 font-semibold">
          <Icon name={icon} className="h-5 w-5 shrink-0" />
          {entry ? pick(entry.title) : warning.code}
        </h3>
        <span className="text-xs opacity-80">
          {warning.code} · {t("error.since")} {formatDateTime(warning.since, lang)}
        </span>
      </header>
      {entry && (
        <dl className="mt-3 grid gap-2 text-sm">
          <div>
            <dt className="text-xs font-semibold opacity-80">{t("error.what")}</dt>
            <dd>{pick(entry.what)}</dd>
          </div>
          <div>
            <dt className="text-xs font-semibold opacity-80">{t("error.serious")}</dt>
            <dd>{pick(entry.serious)}</dd>
          </div>
          <div>
            <dt className="text-xs font-semibold opacity-80">{t("error.action")}</dt>
            <dd>{pick(entry.action)}</dd>
          </div>
        </dl>
      )}
      {(warning.details || warning.scope) && (
        <details className="mt-3 text-xs">
          <summary className="min-h-8 cursor-pointer py-1 font-semibold select-none">{t("error.details")}</summary>
          <code className="mt-1 block break-all whitespace-pre-wrap">
            {[warning.scope, warning.details].filter(Boolean).join(": ")}
          </code>
        </details>
      )}
    </article>
  );
}

const LIGHT: Record<LightColor, { tone: string; icon: IconName }> = {
  green: { tone: "bg-gain-container text-on-gain-container", icon: "check" },
  yellow: { tone: "bg-warn-container text-on-warn-container", icon: "warning" },
  red: { tone: "bg-loss-container text-on-loss-container", icon: "alert" },
  blue: { tone: "bg-info-container text-on-info-container", icon: "clock" },
};

/** Traffic light as symbol + text (never colour alone). */
export function StatusLight({ system, large = false }: { system: SystemLight; large?: boolean }) {
  const { t, pick } = useI18n();
  const light = LIGHT[system.color];
  return (
    <div className="flex items-start gap-3" role="status">
      <span className={`inline-flex shrink-0 items-center justify-center rounded-full ${light.tone} ${large ? "h-10 w-10" : "h-7 w-7"}`} aria-hidden="true">
        <Icon name={light.icon} className={large ? "h-5 w-5" : "h-4 w-4"} strokeWidth={2.2} />
      </span>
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
        className="inline-flex min-h-11 items-center text-sm font-semibold text-accent underline-offset-2 hover:underline"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
      >
        {open ? t("status.hideOthers") : others.length === 1 ? t("status.showOther") : t("status.showOthers", { n: others.length })}
        {!open && serious > 0 && <span className="ml-1 text-warn">({t("status.serious", { n: serious })})</span>}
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
