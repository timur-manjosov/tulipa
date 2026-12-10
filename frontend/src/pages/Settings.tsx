import { useState, type FormEvent } from "react";
import { ProfileSettings } from "../components/profile";
import { Icon } from "../components/icons";
import { Badge, Button, Card, LoadState, PageHeader, ThemeSwitch, inputClass } from "../components/ui";
import { useI18n, type Lang } from "../i18n";
import { api, ApiError, setCsrf } from "../services/api";
import { useApi } from "../services/hooks";
import type { SettingsData } from "../services/types";

export function SettingsPage() {
  const { t, setLang, lang } = useI18n();
  const { data, error, loading, reload } = useApi<SettingsData>("/api/settings", { refreshMs: 300_000 });
  const [key, setKey] = useState("");
  const [keyMsg, setKeyMsg] = useState<string | null>(null);
  const [pw, setPw] = useState({ current: "", next: "", repeat: "" });
  const [pwMsg, setPwMsg] = useState<{ ok: boolean; text: string } | null>(null);

  if (!data) return <LoadState loading={loading} error={error} onRetry={reload} />;

  const changeLang = async (next: Lang) => {
    setLang(next);
    await api.put("/api/settings", { language: next });
    reload();
  };

  const saveKey = async (value: string) => {
    try {
      await api.put("/api/settings", { coingecko_demo_key: value });
      setKey("");
      setKeyMsg(t("app.saved"));
      reload();
    } catch {
      setKeyMsg(t("app.loadError"));
    }
  };

  const changePassword = async (e: FormEvent) => {
    e.preventDefault();
    if (pw.next.length < 10) return setPwMsg({ ok: false, text: t("settings.tooShort") });
    if (pw.next !== pw.repeat) return setPwMsg({ ok: false, text: t("settings.mismatch") });
    try {
      const result = await api.post<{ csrf: string }>("/api/auth/password", { current: pw.current, new: pw.next });
      setCsrf(result.csrf);
      setPw({ current: "", next: "", repeat: "" });
      setPwMsg({ ok: true, text: t("settings.changed") });
    } catch (err) {
      setPwMsg({ ok: false, text: err instanceof ApiError && err.status === 400 ? t("settings.wrongCurrent") : t("app.loadError") });
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title={t("settings.title")} />
      <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="min-w-0">
          <ProfileSettings />
        </div>
        <div className="grid gap-4">
          <Card title={t("theme.label")}>
            <ThemeSwitch labels />
            <p className="mt-3 text-xs text-muted">{t("settings.themeHint")}</p>
          </Card>
          <Card title={t("settings.language")}>
            <div className="inline-flex rounded-full bg-surface2 p-1" role="group" aria-label={t("settings.language")}>
              {(["de", "en"] as const).map((l) => (
                <button
                  key={l}
                  type="button"
                  aria-pressed={lang === l}
                  onClick={() => void changeLang(l)}
                  className={`inline-flex min-h-11 items-center rounded-full px-4 text-sm font-medium transition-colors ${lang === l ? "bg-primary text-on-primary" : "text-muted hover:text-text"}`}
                >
                  {l === "de" ? "Deutsch" : "English"}
                </button>
              ))}
            </div>
          </Card>

          <Card title={t("settings.keys")}>
            <p className="text-sm text-muted">{t("settings.keysIntro")}</p>
            <div className="mt-4">
              <label className="flex flex-wrap items-center gap-2 text-sm font-medium" htmlFor="cg-key">
                {t("settings.coingecko")}
                {data.coingecko_demo_key_set && (
                  <Badge tone="success">
                    {t("settings.keySet")} {data.coingecko_demo_key_hint}
                  </Badge>
                )}
              </label>
              <p className="mt-1 text-xs text-muted">{t("settings.coingeckoHelp")}</p>
              <input id="cg-key" className={inputClass} value={key} onChange={(e) => setKey(e.target.value.trim())} autoComplete="off" spellCheck={false} placeholder="CG-…" />
              <div className="mt-3 flex flex-wrap gap-2">
                <Button onClick={() => void saveKey(key)} disabled={!key}>
                  {t("app.save")}
                </Button>
                {data.coingecko_demo_key_set && (
                  <Button variant="outlined" onClick={() => void saveKey("")}>
                    {t("settings.keyRemove")}
                  </Button>
                )}
              </div>
              {keyMsg && (
                <p className="mt-2 text-xs text-muted" role="status">
                  {keyMsg}
                </p>
              )}
            </div>
          </Card>

          <Card title={t("settings.password")}>
            <form onSubmit={changePassword} className="grid gap-3">
              <label className="text-sm font-medium">
                {t("settings.current")}
                <input type="password" autoComplete="current-password" className={inputClass} value={pw.current} onChange={(e) => setPw({ ...pw, current: e.target.value })} required />
              </label>
              <label className="text-sm font-medium">
                {t("settings.new")}
                <input type="password" autoComplete="new-password" className={inputClass} value={pw.next} onChange={(e) => setPw({ ...pw, next: e.target.value })} required minLength={10} />
              </label>
              <label className="text-sm font-medium">
                {t("settings.repeat")}
                <input type="password" autoComplete="new-password" className={inputClass} value={pw.repeat} onChange={(e) => setPw({ ...pw, repeat: e.target.value })} required />
              </label>
              {pwMsg && (
                <p
                  className={`flex items-start gap-2 rounded-md p-2.5 text-sm ${pwMsg.ok ? "bg-gain-container text-on-gain-container" : "bg-loss-container text-on-loss-container"}`}
                  role={pwMsg.ok ? "status" : "alert"}
                >
                  <Icon name={pwMsg.ok ? "check" : "alert"} className="mt-0.5 h-4 w-4 shrink-0" />
                  {pwMsg.text}
                </p>
              )}
              <Button type="submit" className="justify-self-start">
                {t("app.save")}
              </Button>
            </form>
          </Card>

          <Card title={t("settings.about")} variant="flat">
            <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
              <dt className="text-muted">{t("settings.version")}</dt>
              <dd>Y NOT AI TRADING {data.version}</dd>
              <dt className="text-muted">{t("settings.domain")}</dt>
              <dd className="break-all">{data.domain ?? t("settings.noDomain")}</dd>
            </dl>
            <p className="mt-3 text-xs text-muted">{t("settings.retention", { days: data.log_retention_days, keep: data.backup_keep })}</p>
          </Card>
        </div>
      </div>
    </div>
  );
}
