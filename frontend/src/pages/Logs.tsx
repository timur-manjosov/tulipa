import { useCallback, useEffect, useRef, useState } from "react";
import { Icon, type IconName } from "../components/icons";
import { Badge, Button, Card, Chip, Empty, PageHeader } from "../components/ui";
import { useI18n } from "../i18n";
import { api } from "../services/api";
import { formatDateTime } from "../services/format";
import { useLiveEvent } from "../services/live";
import type { LogRow } from "../services/types";

const LEVELS = ["info", "warning", "error", "trade", "decision"] as const;
const TONE = { info: "muted", warning: "amber", error: "danger", trade: "success", decision: "accent" } as const;
const ICON: Record<(typeof LEVELS)[number], IconName> = { info: "info", warning: "warning", error: "alert", trade: "buy", decision: "reject" };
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
    <div className="space-y-6" data-density="compact">
      <PageHeader title={t("logs.title")}>
        <Button variant={paused ? "primary" : "outlined"} onClick={() => setPaused((p) => !p)}>
          <Icon name={paused ? "play" : "pause"} className="h-4 w-4" />
          {paused ? t("logs.resume") : t("logs.pause")}
        </Button>
      </PageHeader>
      <div className="flex flex-wrap gap-2" role="group" aria-label={t("logs.filter")}>
        <Chip selected={level === ""} onClick={() => setLevel("")}>
          {t("logs.all")}
        </Chip>
        {LEVELS.map((l) => (
          <Chip key={l} selected={level === l} onClick={() => setLevel(l)}>
            {t(`logs.level.${l}`)}
          </Chip>
        ))}
      </div>
      <Card>
        {paused && (
          <p className="mb-3 flex items-center gap-2 rounded-md bg-info-container p-2.5 text-xs text-on-info-container" role="status">
            <Icon name="pause" className="h-4 w-4 shrink-0" />
            {t("logs.pausedNote")}
          </p>
        )}
        {loaded && rows.length === 0 ? (
          <Empty />
        ) : (
          <ol className="divide-y divide-line text-sm">
            {rows.map((r) => (
              <li key={r.id} className="flex flex-col gap-1 py-2 sm:flex-row sm:items-baseline sm:gap-3">
                <time dateTime={r.ts} className="tabular shrink-0 font-mono text-2xs text-muted sm:w-36">
                  {formatDateTime(r.ts, lang)}
                </time>
                <span className="flex shrink-0 items-center gap-2 sm:w-48">
                  <Badge tone={TONE[r.level] ?? "muted"} icon={ICON[r.level]}>
                    {t(`logs.level.${r.level}`)}
                  </Badge>
                  <span className="truncate text-xs text-muted">{r.agent}</span>
                </span>
                <span className="min-w-0 flex-1 break-words">
                  {r.code && <span className="mr-2 font-mono text-xs font-semibold text-warn">{r.code}</span>}
                  {pick(r.message)}
                  {r.details && <span className="mt-0.5 block font-mono text-2xs break-all text-muted">{r.details}</span>}
                </span>
              </li>
            ))}
          </ol>
        )}
        {rows.length >= 200 && (
          <div className="mt-4 flex justify-center border-t border-line pt-4">
            <Button variant="tonal" onClick={() => void load(rows[rows.length - 1]?.id)}>
              {t("logs.more")}
            </Button>
          </div>
        )}
      </Card>
    </div>
  );
}
