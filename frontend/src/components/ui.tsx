import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { glossaryTerm, useI18n } from "../i18n";

export function Logo({ size = 36, withText = true }: { size?: number; withText?: boolean }) {
  // Unique gradient id per instance: a duplicate id inside a hidden (display:none) copy
  // would make the gradient disappear in the visible one.
  const gradient = `ynot-g-${useId().replace(/:/g, "")}`;
  return (
    <span className="inline-flex items-center gap-2.5" aria-label="Y NOT">
      <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true">
        <defs>
          <linearGradient id={gradient} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="#8f91ff" />
            <stop offset="1" stopColor="#5b5df0" />
          </linearGradient>
        </defs>
        <rect x="2" y="2" width="60" height="60" rx="14" fill={`url(#${gradient})`} />
        <path d="M19 15 L32 33 L45 15" fill="none" stroke="#fff" strokeWidth="6" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M32 33 L32 50" fill="none" stroke="#fff" strokeWidth="6" strokeLinecap="round" />
        <path d="M22 40 L42 40" fill="none" stroke="#ffb454" strokeWidth="5" strokeLinecap="round" />
      </svg>
      {withText && (
        <span className="text-lg font-bold tracking-wide">
          Y <span className="text-amber">NOT</span>
        </span>
      )}
    </span>
  );
}

export function Card({ title, children, className = "", action }: { title?: ReactNode; children: ReactNode; className?: string; action?: ReactNode }) {
  return (
    <section className={`rounded-2xl border border-line bg-surface p-4 sm:p-5 ${className}`}>
      {(title || action) && (
        <header className="mb-3 flex items-center justify-between gap-3">
          {title && <h2 className="text-sm font-semibold tracking-wide text-muted uppercase">{title}</h2>}
          {action}
        </header>
      )}
      {children}
    </section>
  );
}

export function Stat({ label, value, sub, valueClass = "", info }: { label: ReactNode; value: ReactNode; sub?: ReactNode; valueClass?: string; info?: string }) {
  return (
    <div className="rounded-2xl border border-line bg-surface p-4">
      <div className="flex items-center gap-1 text-xs text-muted">
        {label}
        {info && <Info term={info} />}
      </div>
      <div className={`tabular mt-1 text-xl font-semibold sm:text-2xl ${valueClass}`}>{value}</div>
      {sub && <div className="mt-1 text-xs text-muted">{sub}</div>}
    </div>
  );
}

/** ⓘ symbol with a one-sentence explanation from the glossary. */
export function Info({ term }: { term: string }) {
  const { lang } = useI18n();
  const [open, setOpen] = useState(false);
  const id = useId();
  const ref = useRef<HTMLSpanElement>(null);
  const entry = glossaryTerm(lang, term);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("click", close);
    return () => document.removeEventListener("click", close);
  }, [open]);
  if (!entry) return null;
  return (
    <span ref={ref} className="relative inline-flex">
      <button
        type="button"
        aria-describedby={open ? id : undefined}
        aria-label={entry[0]}
        onClick={() => setOpen((v) => !v)}
        className="inline-flex h-4 w-4 items-center justify-center rounded-full text-accent hover:text-text"
      >
        <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true">
          <circle cx="8" cy="8" r="7" fill="none" stroke="currentColor" strokeWidth="1.5" />
          <circle cx="8" cy="4.8" r="1" fill="currentColor" />
          <path d="M8 7.2v4.6" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
        </svg>
      </button>
      {open && (
        <span
          id={id}
          role="tooltip"
          className="absolute top-5 left-1/2 z-30 w-64 -translate-x-1/2 rounded-xl border border-line bg-surface2 p-3 text-xs font-normal normal-case text-text shadow-xl"
        >
          <strong className="block text-accent">{entry[0]}</strong>
          {entry[1]}
        </span>
      )}
    </span>
  );
}

export function Empty({ children }: { children?: ReactNode }) {
  const { t } = useI18n();
  return <p className="py-6 text-center text-sm text-muted">{children ?? t("app.empty")}</p>;
}

export function Badge({ children, tone = "accent" }: { children: ReactNode; tone?: "accent" | "amber" | "success" | "danger" | "info" | "muted" }) {
  const tones = {
    info: "border-info/40 bg-info/10 text-info",
    accent: "border-accent/40 bg-accent/10 text-accent",
    amber: "border-amber/40 bg-amber/10 text-amber",
    success: "border-success/40 bg-success/10 text-success",
    danger: "border-danger/40 bg-danger/10 text-danger",
    muted: "border-line bg-surface2 text-muted",
  };
  return <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${tones[tone]}`}>{children}</span>;
}

const CHAIN_COLORS: Record<string, string> = {
  solana: "bg-gradient-to-r from-[#9945ff] to-[#14f195]",
  ethereum: "bg-[#627eea]",
  base: "bg-[#0052ff]",
};

export function ChainBadge({ chain }: { chain: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-xs font-medium capitalize">
      <span className={`h-2.5 w-2.5 rounded-full ${CHAIN_COLORS[chain] ?? "bg-muted"}`} aria-hidden="true" />
      {chain}
    </span>
  );
}

export function Button({
  children,
  onClick,
  variant = "primary",
  type = "button",
  disabled,
  className = "",
}: {
  children: ReactNode;
  onClick?: () => void;
  variant?: "primary" | "ghost" | "danger" | "success";
  type?: "button" | "submit";
  disabled?: boolean;
  className?: string;
}) {
  const styles = {
    primary: "bg-accent-fill text-white hover:bg-accent-fill/85",
    ghost: "border border-line bg-surface2 text-text hover:border-accent/60",
    danger: "bg-danger-fill text-white hover:bg-danger-fill/85",
    success: "bg-success text-bg hover:bg-success/85",
  };
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={`inline-flex min-h-10 items-center justify-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold transition disabled:cursor-not-allowed disabled:opacity-50 ${styles[variant]} ${className}`}
    >
      {children}
    </button>
  );
}

export function ProgressBar({ percent, tone = "accent" }: { percent: number; tone?: "accent" | "amber" | "danger" }) {
  const color = { accent: "bg-accent", amber: "bg-amber", danger: "bg-danger" }[tone];
  const value = Math.max(0, Math.min(100, percent));
  return (
    <div className="h-2.5 w-full overflow-hidden rounded-full bg-surface2" role="progressbar" aria-valuenow={Math.round(value)} aria-valuemin={0} aria-valuemax={100}>
      <div className={`h-full rounded-full ${color} transition-all`} style={{ width: `${value}%` }} />
    </div>
  );
}

export function ConfirmDialog({
  open,
  text,
  confirmLabel,
  danger,
  onConfirm,
  onCancel,
}: {
  open: boolean;
  text: string;
  confirmLabel?: string;
  danger?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  const { t } = useI18n();
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onCancel();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onCancel]);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/60 p-4 sm:items-center" role="dialog" aria-modal="true">
      <div className="w-full max-w-md rounded-2xl border border-line bg-surface p-5 shadow-2xl">
        <p className="text-sm leading-relaxed">{text}</p>
        <div className="mt-5 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
          <Button variant="ghost" onClick={onCancel}>
            {t("app.cancel")}
          </Button>
          <Button variant={danger ? "danger" : "primary"} onClick={onConfirm}>
            {confirmLabel ?? t("app.confirm")}
          </Button>
        </div>
      </div>
    </div>
  );
}

export function PageHeader({ title, intro, children }: { title: string; intro?: string; children?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <h1 className="text-2xl font-bold">{title}</h1>
        {intro && <p className="mt-1 max-w-3xl text-sm text-muted">{intro}</p>}
      </div>
      {children}
    </div>
  );
}

export function LoadState({ loading, error, onRetry }: { loading: boolean; error: Error | null; onRetry: () => void }) {
  const { t } = useI18n();
  if (error) {
    return (
      <div className="rounded-2xl border border-danger/40 bg-danger/10 p-4 text-sm">
        {t("app.loadError")}{" "}
        <button className="underline" onClick={onRetry}>
          {t("app.retry")}
        </button>
      </div>
    );
  }
  if (loading) return <Skeleton lines={3} label={t("app.loading")} />;
  return null;
}

/** Grey placeholder bars while data loads. Screen readers hear the label once. */
export function Skeleton({ lines = 3, label, className = "" }: { lines?: number; label?: string; className?: string }) {
  const { t } = useI18n();
  return (
    <div className={`space-y-2.5 py-2 ${className}`} role="status" aria-live="polite">
      <span className="sr-only">{label ?? t("app.loading")}</span>
      {Array.from({ length: lines }, (_, i) => (
        <div key={i} aria-hidden="true" className="skeleton h-3.5 rounded-md bg-surface2" style={{ width: `${92 - ((i * 17) % 40)}%` }} />
      ))}
    </div>
  );
}

/** Segmented tabs (role=tablist) – e.g. time ranges. Arrow keys move between tabs. */
export function Tabs<T extends string>({
  value,
  options,
  onChange,
  label,
  render,
}: {
  value: T;
  options: readonly T[];
  onChange: (value: T) => void;
  label: string;
  render: (value: T) => ReactNode;
}) {
  const move = (dir: number) => {
    const i = options.indexOf(value);
    const next = options[(i + dir + options.length) % options.length];
    if (next !== undefined) onChange(next);
  };
  return (
    <div
      className="inline-flex rounded-xl border border-line bg-surface2 p-0.5 text-xs"
      role="tablist"
      aria-label={label}
      onKeyDown={(e) => {
        if (e.key === "ArrowRight") move(1);
        if (e.key === "ArrowLeft") move(-1);
      }}
    >
      {options.map((option) => (
        <button
          key={option}
          type="button"
          role="tab"
          aria-selected={value === option}
          tabIndex={value === option ? 0 : -1}
          onClick={() => onChange(option)}
          className={`rounded-lg px-2.5 py-1 font-semibold transition-colors ${value === option ? "bg-accent-fill text-white" : "text-muted hover:text-text"}`}
        >
          {render(option)}
        </button>
      ))}
    </div>
  );
}

export function Disclaimer({ compact = false }: { compact?: boolean }) {
  const { t } = useI18n();
  return (
    <p className={`rounded-xl border border-amber/30 bg-amber/10 text-amber ${compact ? "p-2 text-[11px]" : "p-3 text-xs sm:text-sm"}`} role="note">
      ⚠️ {t("app.disclaimer")}
    </p>
  );
}

export function LanguageSwitch() {
  const { lang, setLang, t } = useI18n();
  return (
    <div className="inline-flex rounded-xl border border-line bg-surface2 p-0.5 text-xs" role="group" aria-label={t("app.language")}>
      {(["de", "en"] as const).map((l) => (
        <button
          key={l}
          type="button"
          onClick={() => setLang(l)}
          aria-pressed={lang === l}
          className={`rounded-lg px-2.5 py-1 font-semibold uppercase ${lang === l ? "bg-accent-fill text-white" : "text-muted hover:text-text"}`}
        >
          {l}
        </button>
      ))}
    </div>
  );
}
