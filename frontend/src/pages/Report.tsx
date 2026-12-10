import { Markdown } from "../components/Markdown";
import { Icon } from "../components/icons";
import { Badge, Button, Card, LoadState, PageHeader, ProgressBar } from "../components/ui";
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
    <div className="space-y-6">
      <PageHeader title={data ? t("report.title", { days: data.test_phase.total_days }) : t("nav.report")}>
        <div className="no-print flex flex-wrap gap-2">
          <Button variant="text" onClick={() => window.print()}>
            <Icon name="printer" className="h-4 w-4" />
            {t("report.print")}
          </Button>
          <a
            href={`/api/report/download?lang=${lang}`}
            className="inline-flex min-h-11 items-center gap-2 rounded-full bg-accent-container px-5 text-sm font-semibold text-on-accent-container transition-[filter] hover:brightness-[1.04]"
          >
            <Icon name="download" className="h-4 w-4" />
            {t("report.download")}
          </a>
        </div>
      </PageHeader>
      {!data ? (
        <LoadState loading={loading} error={error} onRetry={reload} />
      ) : (
        <>
          <Card variant="flat" className="no-print">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2 text-sm">
              {data.final ? <Badge tone="success">{t("report.final")}</Badge> : <span className="text-muted">{t("report.interim", { days: data.test_phase.total_days })}</span>}
              <span className="tabular text-muted">{t("overview.day", { day: Math.min(data.test_phase.day, data.test_phase.total_days), total: data.test_phase.total_days })}</span>
            </div>
            <ProgressBar percent={data.test_phase.percent} label={t("overview.day", { day: Math.min(data.test_phase.day, data.test_phase.total_days), total: data.test_phase.total_days })} />
          </Card>
          <Card as="article" className="report-sheet">
            <div className="mx-auto max-w-[72ch]">
              <Markdown source={data.markdown} />
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
