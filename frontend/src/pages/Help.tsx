import { Icon } from "../components/icons";
import { Card, PageHeader } from "../components/ui";
import { glossaryKeys, glossaryTerm, useI18n } from "../i18n";

export function HelpPage() {
  const { t, lang } = useI18n();
  const terms = glossaryKeys()
    .map((k) => glossaryTerm(lang, k))
    .filter((e): e is [string, string] => e !== null)
    .sort((a, b) => a[0].localeCompare(b[0], lang));
  return (
    <div className="space-y-6">
      <PageHeader title={t("help.title")} intro={t("help.intro")} />
      <Card title={t("help.faq")}>
        <div className="divide-y divide-line">
          {[1, 2, 3].map((n) => (
            <details key={n} className="group py-1" open={n === 1}>
              <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-3 py-2 text-sm font-semibold [&::-webkit-details-marker]:hidden">
                {t(`help.q${n}`)}
                <Icon name="chevronDown" className="h-4 w-4 shrink-0 text-muted transition-transform duration-200 group-open:rotate-180 motion-reduce:transition-none" />
              </summary>
              <p className="max-w-prose pb-3 text-sm leading-relaxed text-muted">{t(`help.a${n}`)}</p>
            </details>
          ))}
        </div>
      </Card>
      <Card title={t("help.glossary")}>
        <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          {terms.map(([term, text]) => (
            <div key={term} className="rounded-md bg-surface2 p-4">
              <dt className="text-sm font-semibold text-text">{term}</dt>
              <dd className="mt-1 text-sm leading-relaxed text-muted">{text}</dd>
            </div>
          ))}
        </dl>
      </Card>
    </div>
  );
}
