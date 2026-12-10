import { useState, type FormEvent } from "react";
import { ProfileSettings } from "../components/profile";
import { Badge, Button, Card, LoadState, PageHeader } from "../components/ui";
import { useI18n, type Lang } from "../i18n";
import { api, ApiError, setCsrf } from "../services/api";
import { useApi } from "../services/hooks";
import type { SettingsData } from "../services/types";

const inputClass = "mt-1 w-full rounded-xl border border-line bg-surface2 px-3 py-2.5 text-base outline-none focus:border-accent";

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
    <div className="space-y-5">
      <PageHeader title={t("settings.title")} />
      <ProfileSettings />
      <Card title={t("settings.language")}>
        <div className="flex gap-2">
          {(["de", "en"] as const).map((l) => (
            <Button key={l} variant={lang === l ? "primary" : "ghost"} onClick={() => void changeLang(l)}>
              {l === "de" ? "Deutsch" : "English"}
            </Button>
          ))}
        </div>
      </Card>

      <Card title={t("settings.keys")}>
        <p className="text-sm text-muted">{t("settings.keysIntro")}</p>
        <div className="mt-4">
          <label className="flex items-center gap-2 text-sm font-medium" htmlFor="cg-key">
            {t("settings.coingecko")}
            {data.coingecko_demo_key_set && (
              <Badge tone="success">
                {t("settings.keySet")} {data.coingecko_demo_key_hint}
              </Badge>
            )}
          </label>
          <p className="mt-1 text-xs text-muted">{t("settings.coingeckoHelp")}</p>
          <div className="mt-2 flex flex-col gap-2 sm:flex-row">
            <input id="cg-key" className={inputClass} value={key} onChange={(e) => setKey(e.target.value.trim())} autoComplete="off" spellCheck={false} placeholder="CG-…" />
            <Button onClick={() => void saveKey(key)} disabled={!key}>
              {t("app.save")}
            </Button>
            {data.coingecko_demo_key_set && (
              <Button variant="ghost" onClick={() => void saveKey("")}>
                {t("settings.keyRemove")}
              </Button>
            )}
          </div>
          {keyMsg && <p className="mt-2 text-xs text-muted">{keyMsg}</p>}
        </div>
      </Card>

      <Card title={t("settings.password")}>
        <form onSubmit={changePassword} className="grid max-w-md gap-3">
          <label className="text-sm text-muted">
            {t("settings.current")}
            <input type="password" autoComplete="current-password" className={inputClass} value={pw.current} onChange={(e) => setPw({ ...pw, current: e.target.value })} required />
          </label>
          <label className="text-sm text-muted">
            {t("settings.new")}
            <input type="password" autoComplete="new-password" className={inputClass} value={pw.next} onChange={(e) => setPw({ ...pw, next: e.target.value })} required minLength={10} />
          </label>
          <label className="text-sm text-muted">
            {t("settings.repeat")}
            <input type="password" autoComplete="new-password" className={inputClass} value={pw.repeat} onChange={(e) => setPw({ ...pw, repeat: e.target.value })} required />
          </label>
          {pwMsg && <p className={`text-sm ${pwMsg.ok ? "text-success" : "text-danger"}`}>{pwMsg.text}</p>}
          <Button type="submit">{t("app.save")}</Button>
        </form>
      </Card>

      <Card title={t("settings.about")}>
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
          <dt className="text-muted">{t("settings.version")}</dt>
          <dd>Y NOT AI TRADING {data.version}</dd>
          <dt className="text-muted">{t("settings.domain")}</dt>
          <dd>{data.domain ?? t("settings.noDomain")}</dd>
        </dl>
        <p className="mt-3 text-xs text-muted">{t("settings.retention", { days: data.log_retention_days, keep: data.backup_keep })}</p>
      </Card>
    </div>
  );
}
