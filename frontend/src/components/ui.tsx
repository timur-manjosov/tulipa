import { createContext, useCallback, useContext, useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode, type RefObject } from "react";
import { glossaryTerm, useI18n } from "../i18n";
import { THEME_CHOICES, useTheme, type ThemeChoice } from "../services/theme";
import { Icon, type IconName } from "./icons";

/*
 * Building blocks of the dashboard. All colours, radii, shadows and durations come from the
 * design tokens (src/design/tokens.css → Tailwind names such as bg-surface, text-muted,
 * rounded-lg). Rules: docs/DESIGN.md.
 */

/** Shared form field styles: visible border (≥ 3:1) and the global focus ring. */
export const inputClass = "mt-1 min-h-11 w-full rounded-md border border-line-strong bg-surface px-3 py-2 text-base text-text placeholder:text-muted";
export const selectClass = "min-h-11 rounded-md border border-line-strong bg-surface px-3 pr-8 text-sm text-text";

export function Logo({ size = 36, withText = true }: { size?: number; withText?: boolean }) {
  // Unique gradient id per instance: a duplicate id inside a hidden (display:none) copy
  // would make the gradient disappear in the visible one.
  const gradient = `ynot-g-${useId().replace(/:/g, "")}`;
  return (
    <span className="inline-flex items-center gap-2.5" aria-label="Y NOT">
      <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true">
        <defs>
          <linearGradient id={gradient} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" style={{ stopColor: "var(--logo-from)" }} />
            <stop offset="1" style={{ stopColor: "var(--logo-to)" }} />
          </linearGradient>
        </defs>
        <rect x="2" y="2" width="60" height="60" rx="16" fill={`url(#${gradient})`} />
        <path d="M19 15 L32 33 L45 15" fill="none" style={{ stroke: "var(--logo-mark)" }} strokeWidth="6" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M32 33 L32 50" fill="none" style={{ stroke: "var(--logo-mark)" }} strokeWidth="6" strokeLinecap="round" />
        <path d="M22 40 L42 40" fill="none" style={{ stroke: "var(--logo-bar)" }} strokeWidth="5" strokeLinecap="round" />
      </svg>
      {withText && (
        <span className="text-lg font-bold tracking-wide">
          Y <span className="text-warn">NOT</span>
        </span>
      )}
    </span>
  );
}

type CardVariant = "raised" | "flat" | "hero";
const CARD: Record<CardVariant, string> = {
  raised: "bg-surface shadow-2",
  flat: "bg-surface2",
  hero: "relative isolate overflow-hidden bg-surface shadow-2",
};

/** Surface without a border: tone (and in light mode a soft shadow) separates it. */
export function Card({
  title,
  children,
  className = "",
  action,
  variant = "raised",
  as: Tag = "section",
}: {
  title?: ReactNode;
  children: ReactNode;
  className?: string;
  action?: ReactNode;
  variant?: CardVariant;
  as?: "section" | "div" | "article";
}) {
  return (
    <Tag className={`rounded-lg p-4 sm:p-5 ${CARD[variant]} ${className}`}>
      {variant === "hero" && <div className="bg-aurora-soft pointer-events-none absolute inset-0 -z-10" aria-hidden="true" />}
      {(title || action) && (
        <header className="mb-4 flex flex-wrap items-center justify-between gap-3">
          {title && <h2 className="text-base font-semibold text-text">{title}</h2>}
          {action}
        </header>
      )}
      {children}
    </Tag>
  );
}

/** Up/down arrow + signed text: profit and loss are never told by colour alone. */
export function Delta({ value, children, size = "sm", className = "" }: { value: number | null; children: ReactNode; size?: "sm" | "md"; className?: string }) {
  const { t } = useI18n();
  const dir = value === null || value === 0 ? 0 : value > 0 ? 1 : -1;
  const tone = dir > 0 ? "bg-gain-container text-on-gain-container" : dir < 0 ? "bg-loss-container text-on-loss-container" : "bg-surface2 text-muted";
  return (
    <span className={`tabular inline-flex items-center gap-1 rounded-full font-semibold whitespace-nowrap ${size === "md" ? "px-2.5 py-1 text-sm" : "px-2 py-0.5 text-xs"} ${tone} ${className}`}>
      {dir !== 0 && <Icon name={dir > 0 ? "arrowUp" : "arrowDown"} className={size === "md" ? "h-4 w-4" : "h-3.5 w-3.5"} strokeWidth={2.2} />}
      {dir !== 0 && <span className="sr-only">{dir > 0 ? t("app.up") : t("app.down")}</span>}
      {children}
    </span>
  );
}

/** Tiny line chart (no axes) for KPI tiles. Decorative: the number next to it carries the value. */
export function Sparkline({ values, className = "h-8 w-24", tone = "accent" }: { values: readonly number[]; className?: string; tone?: "accent" | "gain" | "loss" }) {
  if (values.length < 2) return null;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const points = values.map((v, i) => `${((i / (values.length - 1)) * 100).toFixed(2)},${(28 - ((v - min) / span) * 24).toFixed(2)}`);
  const color = { accent: "text-accent", gain: "text-gain", loss: "text-loss" }[tone];
  return (
    <svg viewBox="0 0 100 32" preserveAspectRatio="none" className={`${className} ${color}`} aria-hidden="true" focusable="false">
      <polyline points={points.join(" ")} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

export function Stat({
  label,
  value,
  sub,
  valueClass = "",
  info,
  delta,
  spark,
  sparkTone,
  size = "md",
  variant = "raised",
}: {
  label: ReactNode;
  value: ReactNode;
  sub?: ReactNode;
  valueClass?: string;
  info?: string;
  delta?: ReactNode;
  spark?: readonly number[];
  sparkTone?: "accent" | "gain" | "loss";
  size?: "md" | "lg";
  variant?: CardVariant;
}) {
  return (
    <div className={`flex flex-col rounded-lg p-4 ${CARD[variant]}`}>
      <div className="flex items-center gap-1 text-xs text-muted">
        {label}
        {info && <Info term={info} />}
      </div>
      <div className="mt-1.5 flex flex-wrap items-end justify-between gap-x-3 gap-y-1">
        <div className={`tabular font-semibold tracking-tight ${size === "lg" ? "text-headline" : "text-title"} ${valueClass}`}>{value}</div>
        {spark && <Sparkline values={spark} tone={sparkTone} />}
      </div>
      {(delta || sub) && (
        <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-muted">
          {delta}
          {sub}
        </div>
      )}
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
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("click", close);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("click", close);
      document.removeEventListener("keydown", esc);
    };
  }, [open]);
  if (!entry) return null;
  return (
    <span ref={ref} className="relative inline-flex align-middle">
      <button
        type="button"
        aria-describedby={open ? id : undefined}
        aria-expanded={open}
        aria-label={entry[0]}
        onClick={() => setOpen((v) => !v)}
        className="hit-44 inline-flex h-5 w-5 items-center justify-center rounded-full text-muted transition-colors hover:text-accent"
      >
        <Icon name="info" className="h-4 w-4" />
      </button>
      {open && (
        <span
          id={id}
          role="tooltip"
          className="fade-enter absolute top-6 left-1/2 z-30 w-64 max-w-[80vw] -translate-x-1/2 rounded-md bg-surface3 p-3 text-xs leading-relaxed font-normal normal-case text-text shadow-3"
        >
          <strong className="mb-0.5 block font-semibold text-text">{entry[0]}</strong>
          {entry[1]}
        </span>
      )}
    </span>
  );
}

/** Calm illustration for empty states: a tulip outline (own drawing). */
function EmptyArt() {
  return (
    <svg viewBox="0 0 64 64" className="h-12 w-12 text-accent" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M32 58V34" />
      <path d="M32 46c-6-1-10-5-11-10c6 0 10 4 11 10z" opacity="0.55" />
      <path d="M32 50c6-1 10-5 11-10c-6 0-10 4-11 10z" opacity="0.55" />
      <path d="M20 14l6 6l6-10l6 10l6-6v8c0 7-5 12-12 12s-12-5-12-12z" />
    </svg>
  );
}

export function EmptyState({ title, children, action, compact = false }: { title?: ReactNode; children?: ReactNode; action?: ReactNode; compact?: boolean }) {
  return (
    <div className={`flex flex-col items-center text-center ${compact ? "gap-2 py-5" : "gap-3 py-10"}`}>
      {!compact && <EmptyArt />}
      {title && <p className="text-sm font-semibold text-text">{title}</p>}
      {children && <p className="max-w-md text-sm text-muted">{children}</p>}
      {action}
    </div>
  );
}

export function Empty({ children }: { children?: ReactNode }) {
  const { t } = useI18n();
  return <EmptyState compact>{children ?? t("app.empty")}</EmptyState>;
}

type Tone = "accent" | "amber" | "success" | "danger" | "info" | "muted";
const TONE_CONTAINER: Record<Tone, string> = {
  accent: "bg-accent-container text-on-accent-container",
  amber: "bg-warn-container text-on-warn-container",
  success: "bg-gain-container text-on-gain-container",
  danger: "bg-loss-container text-on-loss-container",
  info: "bg-info-container text-on-info-container",
  muted: "bg-surface2 text-muted",
};
const TONE_ICON: Partial<Record<Tone, IconName>> = { success: "check", danger: "alert", amber: "warning", info: "info" };

/** Small label. Status tones show a symbol as well as the colour. */
export function Badge({ children, tone = "accent", icon }: { children: ReactNode; tone?: Tone; icon?: IconName | false }) {
  const symbol = icon === false ? undefined : (icon ?? TONE_ICON[tone]);
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium whitespace-nowrap ${TONE_CONTAINER[tone]}`}>
      {symbol && <Icon name={symbol} className="h-3.5 w-3.5" strokeWidth={2.2} />}
      {children}
    </span>
  );
}

/** Filter chip (toggle). */
export function Chip({ children, selected, onClick, count }: { children: ReactNode; selected: boolean; onClick: () => void; count?: number }) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      onClick={onClick}
      className={`hit-44 inline-flex min-h-9 items-center gap-1.5 rounded-full px-3.5 text-xs font-semibold transition-colors duration-150 ${
        selected ? "bg-primary text-on-primary" : "bg-surface2 text-muted hover:bg-surface3 hover:text-text"
      }`}
    >
      {selected && <Icon name="check" className="h-3.5 w-3.5" strokeWidth={2.4} />}
      {children}
      {count !== undefined && <span className="tabular opacity-80">{count}</span>}
    </button>
  );
}

export function ChainBadge({ chain }: { chain: string }) {
  const dot: Record<string, string> = { solana: "bg-chain-solana", ethereum: "bg-chain-ethereum", base: "bg-chain-base" };
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-surface2 px-2 py-0.5 text-xs font-medium text-text capitalize">
      <span className={`h-2 w-2 rounded-full ${dot[chain] ?? "bg-muted"}`} aria-hidden="true" />
      {chain}
    </span>
  );
}

type ButtonVariant = "primary" | "gradient" | "tonal" | "outlined" | "text" | "ghost" | "danger" | "success";
const BUTTON: Record<ButtonVariant, string> = {
  primary: "bg-primary text-on-primary hover:brightness-110",
  // The one main action of a screen (Aurora gradient, white text ≥ 4.5:1).
  gradient: "bg-aurora-primary text-[var(--on-gradient)] shadow-2 hover:brightness-110",
  tonal: "bg-accent-container text-on-accent-container hover:brightness-[1.04]",
  outlined: "border border-line-strong text-text hover:bg-surface2",
  ghost: "border border-line-strong text-text hover:bg-surface2",
  text: "text-accent hover:bg-accent-container",
  danger: "bg-loss-fill text-on-loss-fill hover:brightness-110",
  success: "bg-gain-container text-on-gain-container hover:brightness-[1.04]",
};

export function Button({
  children,
  onClick,
  variant = "primary",
  type = "button",
  disabled,
  className = "",
  size = "md",
  focusKey,
}: {
  children: ReactNode;
  onClick?: () => void;
  variant?: ButtonVariant;
  type?: "button" | "submit";
  disabled?: boolean;
  className?: string;
  size?: "md" | "lg";
  /** data-focus marker (ConfirmDialog uses it to pick the first focused button). */
  focusKey?: string;
}) {
  return (
    <button
      type={type}
      data-focus={focusKey}
      onClick={onClick}
      disabled={disabled}
      className={`inline-flex items-center justify-center gap-2 rounded-full font-semibold transition-[filter,background-color,transform] duration-150 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50 ${
        size === "lg" ? "min-h-12 px-7 text-base" : "min-h-11 px-5 text-sm"
      } ${BUTTON[variant]} ${className}`}
    >
      {children}
    </button>
  );
}

export function ProgressBar({ percent, tone = "accent", label }: { percent: number; tone?: "accent" | "amber" | "danger"; label?: string }) {
  const color = { accent: "bg-aurora", amber: "bg-warn", danger: "bg-loss" }[tone];
  const value = Math.max(0, Math.min(100, percent));
  return (
    <div className="h-2.5 w-full overflow-hidden rounded-full bg-surface3" role="progressbar" aria-label={label} aria-valuenow={Math.round(value)} aria-valuemin={0} aria-valuemax={100}>
      <div className={`h-full origin-left rounded-full ${color} transition-transform duration-500`} style={{ transform: `scaleX(${value / 100})` }} />
    </div>
  );
}

/** Circular progress with the Aurora gradient; the centre holds the readable value. */
export function ProgressRing({ percent, size = 160, stroke = 12, label, children }: { percent: number; size?: number; stroke?: number; label: string; children?: ReactNode }) {
  const gradient = `ring-${useId().replace(/:/g, "")}`;
  const value = Math.max(0, Math.min(100, percent));
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  return (
    <div className="relative inline-grid place-items-center" style={{ width: size, height: size }} role="progressbar" aria-label={label} aria-valuenow={Math.round(value)} aria-valuemin={0} aria-valuemax={100}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="-rotate-90" aria-hidden="true">
        <defs>
          <linearGradient id={gradient} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" style={{ stopColor: "var(--aurora-2)" }} />
            <stop offset="0.5" style={{ stopColor: "var(--aurora-1)" }} />
            <stop offset="1" style={{ stopColor: "var(--aurora-3)" }} />
          </linearGradient>
        </defs>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" style={{ stroke: "var(--surface-3)" }} strokeWidth={stroke} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={`url(#${gradient})`}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c * (1 - value / 100)}
          className="transition-[stroke-dashoffset] duration-700"
        />
      </svg>
      <div className="absolute inset-0 grid place-items-center text-center">{children}</div>
    </div>
  );
}

const FOCUSABLE = "button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex='-1'])";

/** Dialogs and sheets: first focus, focus trap, Esc to close and focus return to the trigger. */
export function useModalFocus(panel: RefObject<HTMLElement | null>, open: boolean, onClose: () => void, initial?: string) {
  // Latest handler in a ref: a parent re-render (live refresh) must not reset focus inside the dialog.
  const close = useRef(onClose);
  useLayoutEffect(() => {
    close.current = onClose;
  });
  useEffect(() => {
    if (!open) return;
    const trigger = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const root = panel.current;
    root?.querySelector<HTMLElement>(initial ?? FOCUSABLE)?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        close.current();
        return;
      }
      if (e.key !== "Tab" || !root) return;
      const items = Array.from(root.querySelectorAll<HTMLElement>(FOCUSABLE));
      const first = items[0];
      const last = items[items.length - 1];
      if (!first || !last) return;
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      trigger?.focus();
    };
  }, [panel, open, initial]);
}

/** Detail sheet: slides up from the bottom on phones, centred panel from sm upwards. */
export function Sheet({ open, title, onClose, children, wide = false }: { open: boolean; title: ReactNode; onClose: () => void; children: ReactNode; wide?: boolean }) {
  const { t } = useI18n();
  const panel = useRef<HTMLDivElement>(null);
  const titleId = useId();
  useModalFocus(panel, open, onClose);
  if (!open) return null;
  return (
    <div className="fade-enter fixed inset-0 z-50 flex items-end justify-center bg-black/45 sm:items-center sm:p-4" onClick={onClose}>
      <div
        ref={panel}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        onClick={(e) => e.stopPropagation()}
        className={`sheet-enter pb-safe max-h-[90dvh] w-full overflow-y-auto rounded-t-xl bg-surface p-5 shadow-3 sm:rounded-xl sm:p-6 ${wide ? "max-w-2xl" : "max-w-lg"}`}
      >
        <div className="mb-4 flex items-start justify-between gap-3">
          <h2 id={titleId} className="text-title min-w-0 font-semibold">
            {title}
          </h2>
          <button type="button" onClick={onClose} aria-label={t("nav.close")} className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-surface2 text-muted hover:text-text">
            <Icon name="close" className="h-5 w-5" />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

/** Dialog with focus trap, Esc to cancel and focus return to the trigger. */
export function ConfirmDialog({
  open,
  text,
  title,
  confirmLabel,
  danger,
  initialFocus = "cancel",
  onConfirm,
  onCancel,
}: {
  open: boolean;
  text: string;
  title?: string;
  confirmLabel?: string;
  danger?: boolean;
  /** Which button has focus first. The Not-Aus dialog focuses "confirm": no extra step. */
  initialFocus?: "confirm" | "cancel";
  onConfirm: () => void;
  onCancel: () => void;
}) {
  const { t } = useI18n();
  const panel = useRef<HTMLDivElement>(null);
  const titleId = useId();
  const textId = useId();
  useModalFocus(panel, open, onCancel, `[data-focus="${initialFocus}"]`);
  if (!open) return null;
  return (
    <div className="fade-enter fixed inset-0 z-50 flex items-end justify-center bg-black/50 p-4 sm:items-center" onClick={onCancel}>
      <div
        ref={panel}
        role="alertdialog"
        aria-modal="true"
        aria-labelledby={title ? titleId : textId}
        aria-describedby={title ? textId : undefined}
        onClick={(e) => e.stopPropagation()}
        className="sheet-enter w-full max-w-md rounded-xl bg-surface p-6 shadow-3"
      >
        {title && (
          <h2 id={titleId} className="mb-2 text-title font-semibold">
            {title}
          </h2>
        )}
        <p id={textId} className="text-sm leading-relaxed">
          {text}
        </p>
        <div className="mt-6 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
          <Button variant="text" onClick={onCancel} focusKey="cancel">
            {t("app.cancel")}
          </Button>
          <Button variant={danger ? "danger" : "primary"} onClick={onConfirm} focusKey="confirm">
            {confirmLabel ?? t("app.confirm")}
          </Button>
        </div>
      </div>
    </div>
  );
}

export function PageHeader({ title, intro, children }: { title: string; intro?: string; children?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        <h1 className="text-headline font-semibold">{title}</h1>
        {intro && <p className="mt-1.5 max-w-[70ch] text-sm text-muted">{intro}</p>}
      </div>
      {children && <div className="flex flex-wrap items-center gap-2">{children}</div>}
    </div>
  );
}

export function LoadState({ loading, error, onRetry }: { loading: boolean; error: Error | null; onRetry: () => void }) {
  const { t } = useI18n();
  if (error) {
    return (
      <div className="flex flex-col items-start gap-3 rounded-lg bg-loss-container p-4 text-sm text-on-loss-container sm:flex-row sm:items-center sm:justify-between" role="alert">
        <span className="inline-flex items-center gap-2">
          <Icon name="alert" className="h-5 w-5 shrink-0" />
          {t("app.loadError")}
        </span>
        <Button variant="outlined" onClick={onRetry}>
          {t("app.retry")}
        </Button>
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
    <div className={`space-y-3 py-2 ${className}`} role="status" aria-live="polite">
      <span className="sr-only">{label ?? t("app.loading")}</span>
      {Array.from({ length: lines }, (_, i) => (
        <div key={i} aria-hidden="true" className="skeleton h-3.5 rounded-full bg-surface3" style={{ width: `${92 - ((i * 17) % 40)}%` }} />
      ))}
    </div>
  );
}

/** Segmented tabs (role=tablist) with a sliding indicator. Arrow keys, Home and End move. */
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
  const list = useRef<HTMLDivElement>(null);
  const [box, setBox] = useState<{ x: number; w: number } | null>(null);
  const measure = useCallback(() => {
    const el = list.current?.querySelector<HTMLElement>('[aria-selected="true"]');
    if (el) setBox({ x: el.offsetLeft, w: el.offsetWidth });
  }, []);
  useLayoutEffect(measure, [measure, value, options, render]);
  useEffect(() => {
    window.addEventListener("resize", measure);
    return () => window.removeEventListener("resize", measure);
  }, [measure]);
  const select = (next: T | undefined) => {
    if (next === undefined) return;
    onChange(next);
    requestAnimationFrame(() => list.current?.querySelector<HTMLElement>('[aria-selected="true"]')?.focus());
  };
  const move = (dir: number) => {
    const i = options.indexOf(value);
    select(options[(i + dir + options.length) % options.length]);
  };
  return (
    <div
      ref={list}
      className="relative inline-flex rounded-full bg-surface2 p-1 text-xs"
      role="tablist"
      aria-label={label}
      onKeyDown={(e) => {
        if (e.key === "ArrowRight") move(1);
        else if (e.key === "ArrowLeft") move(-1);
        else if (e.key === "Home") select(options[0]);
        else if (e.key === "End") select(options[options.length - 1]);
        else return;
        e.preventDefault();
      }}
    >
      {box && box.w > 0 && (
        <span
          aria-hidden="true"
          className="absolute top-1 bottom-1 left-0 rounded-full bg-primary shadow-1 transition-transform duration-200 ease-standard"
          style={{ width: box.w, transform: `translateX(${box.x}px)` }}
        />
      )}
      {options.map((option) => {
        const active = value === option;
        return (
          <button
            key={option}
            type="button"
            role="tab"
            aria-selected={active}
            tabIndex={active ? 0 : -1}
            onClick={() => onChange(option)}
            className={`hit-44 relative z-10 min-h-8 rounded-full px-3 font-semibold transition-colors duration-200 ${active ? (box ? "text-on-primary" : "bg-primary text-on-primary") : "text-muted hover:text-text"}`}
          >
            {render(option)}
          </button>
        );
      })}
    </div>
  );
}

/** Toggle switch (role=switch). */
export function Switch({ checked, onChange, label, disabled }: { checked: boolean; onChange: (next: boolean) => void; label: string; disabled?: boolean }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={`hit-44 relative inline-flex h-7 w-12 shrink-0 items-center rounded-full border-2 transition-colors duration-200 disabled:opacity-50 ${
        checked ? "border-primary bg-primary" : "border-line-strong bg-surface2"
      }`}
    >
      <span
        aria-hidden="true"
        className={`inline-block h-5 w-5 rounded-full shadow-1 transition-transform duration-200 ease-spring ${checked ? "translate-x-[22px] bg-[var(--on-primary)]" : "translate-x-0.5 bg-[var(--line-strong)]"}`}
      />
    </button>
  );
}

/** "Nur Spielgeld – keine Finanzberatung": calm, but on every page. */
export function Disclaimer({ compact = false }: { compact?: boolean }) {
  const { t } = useI18n();
  return (
    <p className={`flex items-start gap-2 text-muted ${compact ? "text-2xs" : "rounded-md bg-surface2 p-3 text-xs sm:text-sm"}`} role="note">
      <Icon name="warning" className={`shrink-0 text-warn ${compact ? "mt-px h-3.5 w-3.5" : "mt-0.5 h-4 w-4"}`} />
      <span>{t("app.disclaimer")}</span>
    </p>
  );
}

export function LanguageSwitch() {
  const { lang, setLang, t } = useI18n();
  return (
    <div className="inline-flex rounded-full bg-surface2 p-1 text-xs" role="group" aria-label={t("app.language")}>
      {(["de", "en"] as const).map((l) => (
        <button
          key={l}
          type="button"
          onClick={() => setLang(l)}
          aria-pressed={lang === l}
          className={`hit-44 min-h-8 rounded-full px-2.5 font-semibold uppercase transition-colors ${lang === l ? "bg-primary text-on-primary" : "text-muted hover:text-text"}`}
        >
          {l}
        </button>
      ))}
    </div>
  );
}

const THEME_ICON: Record<ThemeChoice, IconName> = { system: "monitor", light: "sun", dark: "moon" };

/** Light / dark / system. The choice is remembered (if storage is available). */
export function ThemeSwitch({ labels = false }: { labels?: boolean }) {
  const { t } = useI18n();
  const [choice, setChoice] = useTheme();
  return (
    <div className="inline-flex flex-wrap rounded-full bg-surface2 p-1" role="group" aria-label={t("theme.label")}>
      {THEME_CHOICES.map((c) => (
        <button
          key={c}
          type="button"
          onClick={() => setChoice(c)}
          aria-pressed={choice === c}
          aria-label={labels ? undefined : t(`theme.${c}`)}
          title={labels ? undefined : t(`theme.${c}`)}
          className={`inline-flex items-center justify-center gap-2 rounded-full transition-colors ${labels ? "min-h-11 px-4 text-sm font-medium" : "hit-44 h-8 w-8"} ${
            choice === c ? "bg-primary text-on-primary" : "text-muted hover:text-text"
          }`}
        >
          <Icon name={THEME_ICON[c]} className="h-4 w-4" />
          {labels && t(`theme.${c}`)}
        </button>
      ))}
    </div>
  );
}

/* ── Toasts ──────────────────────────────────────────────────────────────────────── */

interface ToastItem {
  id: number;
  text: string;
  tone: "info" | "success" | "danger";
}
const ToastContext = createContext<(text: string, tone?: ToastItem["tone"]) => void>(() => undefined);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const next = useRef(1);
  const push = useCallback((text: string, tone: ToastItem["tone"] = "info") => {
    const id = next.current++;
    setItems((list) => [...list.slice(-2), { id, text, tone }]);
    window.setTimeout(() => setItems((list) => list.filter((x) => x.id !== id)), 5000);
  }, []);
  const tones = { info: "bg-surface3 text-text", success: "bg-gain-container text-on-gain-container", danger: "bg-loss-container text-on-loss-container" };
  const icons: Record<ToastItem["tone"], IconName> = { info: "info", success: "check", danger: "alert" };
  return (
    <ToastContext.Provider value={push}>
      {children}
      <div className="pointer-events-none fixed inset-x-0 bottom-20 z-50 flex flex-col items-center gap-2 px-4 lg:bottom-6" role="status" aria-live="polite">
        {items.map((item) => (
          <div key={item.id} className={`sheet-enter pointer-events-auto flex max-w-md items-center gap-2 rounded-md px-4 py-3 text-sm font-medium shadow-3 ${tones[item.tone]}`}>
            <Icon name={icons[item.tone]} className="h-5 w-5 shrink-0" />
            {item.text}
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  return useContext(ToastContext);
}

/** Expand/collapse with an animated height (grid-template-rows), no layout jump. */
export function Collapse({ open, children, id }: { open: boolean; children: ReactNode; id?: string }) {
  return (
    <div id={id} className="collapse-grid" data-open={open}>
      <div {...(open ? {} : { inert: true })}>{children}</div>
    </div>
  );
}
