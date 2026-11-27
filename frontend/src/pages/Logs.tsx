import { useCallback, useEffect, useRef, useState } from "react";
import { Badge, Button, Card, Empty, PageHeader } from "../components/ui";
import { useI18n } from "../i18n";
import { api } from "../services/api";
import { formatDateTime } from "../services/format";
import { useLiveEvent } from "../services/live";
import type { LogRow } from "../services/types";

const LEVELS = ["info", "warning", "error", "trade", "decision"] as const;
const TONE = { info: "muted", warning: "amber", error: "danger", trade: "success", decision: "accent" } as const;
const MAX_ROWS = 1000;

export function LogsPage() {
  const { t, lang, pick } = useI18n();
  const [rows, setRows] = useState<LogRow[]>([]);
  const [level, setLevel] = useState<string>("");
  const [paused, setPaused] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const pausedRef = useRef(paused);
  pausedRef.current = paused;

  const load = useCallback(
    async (before?: number) => {
      const params = new URLSearchParams({ limit: "200" });
      if (level) params.set("level", level);
      if (before) params.set("before", String(before));
      const data = await api.get<{ logs: LogRow[] }>(`/api/logs?${params.toString()}`);
      setRows((prev) => (before ? [...prev, ...data.logs] : data.logs));
      setLoaded(true);
    },
    [level],
  );

  useEffect(() => {
    void load();
  }, [load]);

  useLiveEvent(["log"], (event) => {
    if (pausedRef.current) return;
    const row = event.data as unknown as LogRow;
    if (level && row.level !== level) return;
    setRows((prev) => [row, ...prev].slice(0, MAX_ROWS));
  });

  return (
    <div className="space-y-5">
      <PageHeader title={t("logs.title")}>
        <div className="flex flex-wrap gap-2">
          <select value={level} onChange={(e) => setLevel(e.target.value)} className="rounded-xl border border-line bg-surface2 px-3 py-2 text-sm" aria-label="Level">
            <option value="">{t("logs.all")}</option>
            {LEVELS.map((l) => (
              <option key={l} value={l}>
                {t(`logs.level.${l}`)}
              </option>
            ))}
          </select>
          <Button variant="ghost" onClick={() => setPaused((p) => !p)}>
            {paused ? t("logs.resume") : t("logs.pause")}
          </Button>
        </div>
      </PageHeader>
      <Card>
        {loaded && rows.length === 0 ? (
          <Empty />
        ) : (
          <ul className="divide-y divide-line/50 font-mono text-xs">
            {rows.map((r) => (
              <li key={r.id} className="flex flex-col gap-1 py-2 sm:flex-row sm:gap-3">
                <span className="tabular shrink-0 text-muted sm:w-36">{formatDateTime(r.ts, lang)}</span>
                <span className="flex shrink-0 items-center gap-2 sm:w-44">
                  <Badge tone={TONE[r.level] ?? "muted"}>{t(`logs.level.${r.level}`)}</Badge>
                  <span className="text-muted">{r.agent}</span>
                </span>
                <span className="min-w-0 flex-1 font-sans text-sm break-words">
                  {r.code && <span className="mr-2 text-amber">{r.code}</span>}
                  {pick(r.message)}
                  {r.details && <span className="block text-xs text-muted break-all">{r.details}</span>}
                </span>
              </li>
            ))}
          </ul>
        )}
        {rows.length >= 200 && (
          <div className="mt-4 text-center">
            <Button variant="ghost" onClick={() => void load(rows[rows.length - 1]?.id)}>
              {t("logs.more")}
            </Button>
          </div>
        )}
      </Card>
    </div>
  );
}
