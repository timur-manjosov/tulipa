import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { Footer } from "../components/Layout";
import { Icon } from "../components/icons";
import { Button, Logo } from "../components/ui";
import { useI18n } from "../i18n";
import { ApiError } from "../services/api";
import { useAuth } from "../services/hooks";
import { PublicTopBar, usePublicInfo } from "./Start";

export function LoginPage() {
  const { t } = useI18n();
  const { login, status } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const info = usePublicInfo();
  const [password, setPassword] = useState("");
  const [visible, setVisible] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (status === "in") {
    const from = (location.state as { from?: string } | null)?.from;
    return <Navigate to={from ?? "/app/cockpit"} replace />;
  }

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(password);
      navigate("/app/cockpit", { replace: true });
    } catch (err) {
      if (err instanceof ApiError && err.status === 429) setError(t("login.locked"));
      else if (err instanceof ApiError && err.status === 409) setError(t("start.noPassword"));
      else setError(t("login.wrong"));
    } finally {
      setBusy(false);
    }
  };

  const insecure = typeof window !== "undefined" && window.location.protocol === "http:" && !["localhost", "127.0.0.1"].includes(window.location.hostname);

  return (
    <div className="bg-mesh flex min-h-dvh flex-col">
      <main className="mx-auto flex w-full max-w-md flex-1 flex-col px-4 py-6">
        <PublicTopBar />
        <form onSubmit={submit} className="page-enter shadow-2 mt-14 rounded-xl bg-surface p-6 sm:p-8">
          <div className="flex flex-col items-center text-center">
            <Logo size={56} withText={false} />
            <h1 className="text-headline mt-4 font-semibold">{t("login.title")}</h1>
          </div>
          <label className="mt-7 block text-sm font-medium text-text" htmlFor="password">
            {t("login.password")}
          </label>
          <div className="relative mt-1.5">
            <input
              id="password"
              type={visible ? "text" : "password"}
              autoComplete="current-password"
              autoFocus
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              aria-invalid={error ? true : undefined}
              aria-describedby={error ? "login-error" : undefined}
              className="min-h-12 w-full rounded-md border border-line-strong bg-surface px-3 pr-12 text-base text-text"
            />
            <button
              type="button"
              onClick={() => setVisible((v) => !v)}
              aria-pressed={visible}
              aria-label={visible ? t("login.hide") : t("login.show")}
              title={visible ? t("login.hide") : t("login.show")}
              className="absolute inset-y-0 right-0 inline-flex w-12 items-center justify-center rounded-r-md text-muted transition-colors hover:text-text"
            >
              <Icon name={visible ? "eyeOff" : "eye"} className="h-5 w-5" />
            </button>
          </div>
          {error && (
            <p id="login-error" className="mt-3 flex items-start gap-2 rounded-md bg-loss-container p-3 text-sm text-on-loss-container" role="alert">
              <Icon name="alert" className="mt-0.5 h-4 w-4 shrink-0" />
              {error}
            </p>
          )}
          <Button type="submit" variant="gradient" size="lg" disabled={busy || !password} className="mt-6 w-full">
            {t("login.submit")}
          </Button>
          <p className="mt-5 text-xs leading-relaxed text-muted">{t("login.forgot")}</p>
          {(insecure || (info && !info.https && insecure)) && (
            <p className="mt-3 flex items-start gap-2 rounded-md bg-warn-container p-3 text-xs text-on-warn-container">
              <Icon name="warning" className="mt-px h-4 w-4 shrink-0" />
              {t("login.httpWarning")}
            </p>
          )}
        </form>
        <div className="flex-1" />
        <Footer />
      </main>
    </div>
  );
}
