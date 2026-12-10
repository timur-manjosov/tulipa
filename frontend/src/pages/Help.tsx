import { Card, PageHeader } from "../components/ui";
import { glossaryKeys, glossaryTerm, useI18n } from "../i18n";

export function HelpPage() {
  const { t, lang } = useI18n();
  const terms = glossaryKeys()
    .map((k) => glossaryTerm(lang, k))
    .filter((e): e is [string, string] => e !== null)
    .sort((a, b) => a[0].localeCompare(b[0], lang));
  return (
    <div className="space-y-5">
      <PageHeader title={t("help.title")} intro={t("help.intro")} />
      <Card title={t("help.faq")}>
        <dl className="space-y-4 text-sm">
          {[1, 2, 3].map((n) => (
            <div key={n}>
              <dt className="font-semibold">{t(`help.q${n}`)}</dt>
              <dd className="mt-1 text-muted">{t(`help.a${n}`)}</dd>
            </div>
          ))}
        </dl>
      </Card>
      <Card title={t("help.glossary")}>
        <dl className="grid gap-4 sm:grid-cols-2">
          {terms.map(([term, text]) => (
            <div key={term} className="rounded-md border border-line bg-surface2/50 p-3">
              <dt className="font-semibold text-accent">{term}</dt>
              <dd className="mt-1 text-sm text-muted">{text}</dd>
            </div>
          ))}
        </dl>
      </Card>
    </div>
  );
}
