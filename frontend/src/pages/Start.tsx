import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Footer } from "../components/Layout";
import { Icon } from "../components/icons";
import { Badge, Disclaimer, LanguageSwitch, Logo, ThemeSwitch } from "../components/ui";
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

/** Top bar of the public pages (Start, Login): logo, theme and language. */
export function PublicTopBar({ logoSize = 36 }: { logoSize?: number }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <Logo size={logoSize} />
      <div className="flex items-center gap-2">
        <ThemeSwitch />
        <LanguageSwitch />
      </div>
    </div>
  );
}

export function StartPage() {
  const { t, lang } = useI18n();
  const { status } = useAuth();
  const info = usePublicInfo();
  return (
    <div className="bg-mesh flex min-h-dvh flex-col">
      <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col px-4 py-6 sm:py-10">
        <PublicTopBar logoSize={40} />
        <section className="page-enter mt-12 flex flex-1 flex-col items-center text-center sm:mt-20">
          <Logo size={88} withText={false} />
          <h1 className="text-display mt-8 font-bold tracking-tight">
            Y <span className="text-aurora">NOT</span> AI TRADING
          </h1>
          <p className="mt-5 max-w-xl text-lg text-text">{t("start.tagline")}</p>
          <p className="mt-3 max-w-xl text-sm leading-relaxed text-muted">{t("start.description")}</p>
          <div className="mt-6 flex flex-wrap justify-center gap-2">
            <Badge tone="success">{t("start.badgePaper")}</Badge>
            {info && (
              <>
                <Badge tone="accent" icon={false}>
                  {t("start.badgeVirtual", { capital: eurText(info.start_capital_eur, lang) })}
                </Badge>
                <Badge tone="muted" icon="clock">
                  {t("start.badgeTest", { days: info.test_phase_days })}
                </Badge>
              </>
            )}
          </div>
          {info && !info.has_password && (
            <p className="mt-6 flex max-w-xl items-start gap-2 rounded-md bg-loss-container p-3 text-left text-sm text-on-loss-container" role="alert">
              <Icon name="alert" className="mt-0.5 h-4 w-4 shrink-0" />
              {t("start.noPassword")}
            </p>
          )}
          <Link
            to={status === "in" ? "/app/cockpit" : "/login"}
            className="bg-aurora-primary shadow-2 mt-10 inline-flex min-h-12 items-center gap-2 rounded-full px-8 text-base font-semibold text-[var(--on-gradient)] transition-[filter,transform] duration-150 hover:brightness-110 active:scale-[0.98]"
          >
            {t("start.open")}
            <Icon name="chevronRight" className="h-5 w-5" strokeWidth={2.2} />
          </Link>
          <div className="mt-10 w-full max-w-xl text-left">
            <Disclaimer />
          </div>
        </section>
        <Footer disclaimer={false} />
      </main>
    </div>
  );
}
