import { Area, AreaChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useI18n } from "../i18n";
import { formatDateTime, formatEur, toNumber } from "../services/format";
import { Empty } from "./ui";

export function EquityChart({ points, start }: { points: { ts: string; equity_eur: string }[]; start: string }) {
  const { lang } = useI18n();
  const data = points
    .map((p) => ({ t: new Date(p.ts).getTime(), v: toNumber(p.equity_eur) }))
    .filter((p): p is { t: number; v: number } => p.v !== null);
  if (data.length < 2) return <Empty />;
  const startValue = toNumber(start) ?? 0;
  const values = data.map((d) => d.v);
  const min = Math.min(startValue, ...values);
  const max = Math.max(startValue, ...values);
  const pad = Math.max((max - min) * 0.15, 0.05);
  return (
    <div className="h-56 w-full sm:h-72">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
          <defs>
            <linearGradient id="eq" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#7a7cff" stopOpacity={0.45} />
              <stop offset="100%" stopColor="#7a7cff" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke="#222c48" strokeDasharray="3 3" vertical={false} />
          <XAxis
            dataKey="t"
            type="number"
            domain={["dataMin", "dataMax"]}
            tickFormatter={(t: number) => new Date(t).toLocaleDateString(lang === "de" ? "de-DE" : "en-GB", { day: "2-digit", month: "2-digit" })}
            stroke="#8d95b3"
            fontSize={11}
            minTickGap={40}
          />
          <YAxis
            domain={[min - pad, max + pad]}
            tickFormatter={(v: number) => formatEur(v, lang, 2)}
            stroke="#8d95b3"
            fontSize={11}
            width={78}
          />
          <ReferenceLine y={startValue} stroke="#ffb454" strokeDasharray="4 4" />
          <Tooltip
            contentStyle={{ background: "#171f36", border: "1px solid #222c48", borderRadius: 12, fontSize: 12 }}
            labelFormatter={(t) => formatDateTime(new Date(Number(t)).toISOString(), lang)}
            formatter={(v) => [formatEur(Number(v), lang, 4), ""]}
          />
          <Area type="monotone" dataKey="v" stroke="#7a7cff" strokeWidth={2} fill="url(#eq)" isAnimationActive={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
