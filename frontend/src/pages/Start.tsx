import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Footer } from "../components/Layout";
import { Badge, Disclaimer, LanguageSwitch, Logo } from "../components/ui";
import { useI18n } from "../i18n";
import { eurText } from "../services/format";
import { api } from "../services/api";
import { useAuth } from "../services/hooks";
import type { PublicInfo } from "../services/types";

export function usePublicInfo(): PublicInfo | null {
  const [info, setInfo] = useState<PublicInfo | null>(null);
  const { setLang } = useI18n();
  useEffect(() => {
    api
      .get<PublicInfo>("/api/public/info")
      .then((data) => {
        setInfo(data);
        try {
          if (!localStorage.getItem("tulipa.lang")) setLang(data.language);
        } catch {
          // ignore
        }
      })
      .catch(() => undefined);
  }, [setLang]);
  return info;
}

export function StartPage() {
  const { t, lang } = useI18n();
  const { status } = useAuth();
  const info = usePublicInfo();
  return (
    <div className="bg-grid flex min-h-dvh flex-col">
      <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col px-4 py-6 sm:py-10">
        <div className="flex items-center justify-between">
          <Logo size={40} />
          <LanguageSwitch />
        </div>
        <section className="mt-12 flex flex-1 flex-col items-center text-center sm:mt-20">
          <Logo size={88} withText={false} />
          <h1 className="mt-6 text-4xl font-bold tracking-tight sm:text-5xl">
            Y <span className="text-amber">NOT</span> AI TRADING
          </h1>
          <p className="mt-4 max-w-xl text-lg text-text/90">{t("start.tagline")}</p>
          <p className="mt-3 max-w-xl text-sm text-muted">{t("start.description")}</p>
          <div className="mt-6 flex flex-wrap justify-center gap-2">
            <Badge tone="success">● {t("start.badgePaper")}</Badge>
            {info && (
              <>
                <Badge tone="accent">{t("start.badgeVirtual", { capital: eurText(info.start_capital_eur, lang) })}</Badge>
                <Badge tone="amber">{t("start.badgeTest", { days: info.test_phase_days })}</Badge>
              </>
            )}
          </div>
          <div className="mt-8 w-full max-w-xl">
            <Disclaimer />
          </div>
          {info && !info.has_password && (
            <p className="mt-4 rounded-xl border border-danger/40 bg-danger/10 p-3 text-sm">{t("start.noPassword")}</p>
          )}
          <Link
            to={status === "in" ? "/app/cockpit" : "/login"}
            className="glow mt-8 inline-flex min-h-12 items-center rounded-2xl bg-accent-fill px-8 text-base font-semibold text-white transition hover:bg-accent-fill/85"
          >
            {t("start.open")} →
          </Link>
        </section>
        <Footer />
      </div>
    </div>
  );
}
