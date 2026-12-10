import { useId, useState } from "react";
import { Area, AreaChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useI18n } from "../i18n";
import { axisTick, formatDateTime, formatEur, toNumber } from "../services/format";
import { Empty } from "./ui";

const reducedMotion = () => typeof window !== "undefined" && typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function ChartTooltip({ active, payload, label }: { active?: boolean; payload?: readonly { value?: unknown }[]; label?: unknown }) {
  const { lang } = useI18n();
  const value = payload?.[0]?.value;
  if (!active || value === undefined) return null;
  return (
    <div className="rounded-md bg-surface3 px-3 py-2 text-xs shadow-3">
      <div className="text-muted">{formatDateTime(new Date(Number(label)).toISOString(), lang)}</div>
      <div className="tabular mt-0.5 text-sm font-semibold text-text">{formatEur(Number(value), lang, 4)}</div>
    </div>
  );
}

/**
 * Equity curve. Colours come from the chart tokens (--chart-*), the line is the Aurora
 * gradient, the start capital is a dashed reference. Keyboard: Recharts' accessibility layer
 * (focus the chart, arrow keys move the read point); screen readers get a text summary.
 */
export function EquityChart({ points, start, height = "h-56 sm:h-72" }: { points: { ts: string; equity_eur: string }[]; start: string; height?: string }) {
  const { t, lang } = useI18n();
  const id = useId().replace(/:/g, "");
  const [animate, setAnimate] = useState(() => !reducedMotion());
  const data = points
    .map((p) => ({ t: new Date(p.ts).getTime(), v: toNumber(p.equity_eur) }))
    .filter((p): p is { t: number; v: number } => p.v !== null);
  if (data.length < 2) return <Empty />;
  const startValue = toNumber(start) ?? 0;
  const values = data.map((d) => d.v);
  const lo = Math.min(...values);
  const hi = Math.max(...values);
  const min = Math.min(startValue, lo);
  const max = Math.max(startValue, hi);
  const pad = Math.max((max - min) * 0.15, 0.05);
  const span = (data.at(-1)?.t ?? 0) - (data[0]?.t ?? 0);
  const summary = t("cockpit.hero.summary", {
    first: formatEur(data[0]?.v ?? null, lang),
    last: formatEur(data.at(-1)?.v ?? null, lang),
    min: formatEur(lo, lang),
    max: formatEur(hi, lang),
  });
  return (
    <figure className={`tulipa-chart w-full ${height}`}>
      <figcaption className="sr-only">{summary}</figcaption>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 8, right: 4, bottom: 0, left: 0 }} accessibilityLayer>
          <defs>
            <linearGradient id={`fill-${id}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" style={{ stopColor: "var(--chart-fill-from)" }} />
              <stop offset="100%" style={{ stopColor: "var(--chart-fill-to)" }} />
            </linearGradient>
            <linearGradient id={`line-${id}`} x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" style={{ stopColor: "var(--aurora-2)" }} />
              <stop offset="55%" style={{ stopColor: "var(--aurora-1)" }} />
              <stop offset="100%" style={{ stopColor: "var(--aurora-3)" }} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="2 6" vertical={false} />
          <XAxis
            dataKey="t"
            type="number"
            domain={["dataMin", "dataMax"]}
            tickFormatter={(v: number) => axisTick(v, span, lang)}
            fontSize={12}
            minTickGap={48}
            axisLine={false}
            tickLine={false}
          />
          <YAxis domain={[min - pad, max + pad]} tickFormatter={(v: number) => formatEur(v, lang, 2)} fontSize={12} width={80} axisLine={false} tickLine={false} />
          <ReferenceLine y={startValue} strokeDasharray="5 5" strokeWidth={1.5} ifOverflow="extendDomain" />
          <Tooltip content={<ChartTooltip />} cursor={{ strokeDasharray: "3 3" }} />
          <Area
            type="monotone"
            dataKey="v"
            stroke={`url(#line-${id})`}
            strokeWidth={2.5}
            fill={`url(#fill-${id})`}
            isAnimationActive={animate}
            animationDuration={900}
            onAnimationEnd={() => setAnimate(false)}
            activeDot={{ r: 5, strokeWidth: 2 }}
          />
        </AreaChart>
      </ResponsiveContainer>
    </figure>
  );
}
