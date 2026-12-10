import { lazy, Suspense } from "react";
import { Empty, Skeleton } from "./ui";

// The chart library is the largest part of the dashboard (own "charts" chunk). It is only
// downloaded when there is a curve to draw – a fresh installation never needs it.
const EquityChart = lazy(() => import("./EquityChart").then((m) => ({ default: m.EquityChart })));

export function LazyEquityChart({ points, start, height = "h-56 sm:h-72" }: { points: { ts: string; equity_eur: string }[]; start: string; height?: string }) {
  if (points.length < 2) return <Empty />;
  return (
    <Suspense fallback={<Skeleton lines={5} className={height} />}>
      <EquityChart points={points} start={start} height={height} />
    </Suspense>
  );
}
