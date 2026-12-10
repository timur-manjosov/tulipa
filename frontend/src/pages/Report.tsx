import { Markdown } from "../components/Markdown";
import { Badge, Card, LoadState, PageHeader, ProgressBar } from "../components/ui";
import { useI18n } from "../i18n";
import { useApi } from "../services/hooks";
import type { TestPhase } from "../services/types";

export function ReportPage() {
  const { t, lang } = useI18n();
  const { data, error, loading, reload } = useApi<{ final: boolean; markdown: string; created_at: string | null; test_phase: TestPhase }>(
    `/api/report?lang=${lang}`,
    { refreshMs: 120_000 },
  );
  return (
    <div className="space-y-5">
      <PageHeader title={data ? t("report.title", { days: data.test_phase.total_days }) : t("nav.report")}>
        <a
          href={`/api/report/download?lang=${lang}`}
          className="inline-flex min-h-10 items-center rounded-xl border border-line bg-surface2 px-4 text-sm font-semibold hover:border-accent/60"
        >
          ⬇ {t("report.download")}
        </a>
      </PageHeader>
      {!data ? (
        <LoadState loading={loading} error={error} onRetry={reload} />
      ) : (
        <>
          <Card>
            <div className="mb-2 flex items-center justify-between text-sm">
              {data.final ? <Badge tone="success">{t("report.final")}</Badge> : <span className="text-muted">{t("report.interim", { days: data.test_phase.total_days })}</span>}
              <span className="tabular text-muted">{t("overview.day", { day: Math.min(data.test_phase.day, data.test_phase.total_days), total: data.test_phase.total_days })}</span>
            </div>
            <ProgressBar percent={data.test_phase.percent} />
          </Card>
          <Card>
            <Markdown source={data.markdown} />
          </Card>
        </>
      )}
    </div>
  );
}
