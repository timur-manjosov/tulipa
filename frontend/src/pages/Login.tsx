import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { Footer } from "../components/Layout";
import { Button, LanguageSwitch, Logo } from "../components/ui";
import { useI18n } from "../i18n";
import { ApiError } from "../services/api";
import { useAuth } from "../services/hooks";
import { usePublicInfo } from "./Start";

export function LoginPage() {
  const { t } = useI18n();
  const { login, status } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const info = usePublicInfo();
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (status === "in") {
    const from = (location.state as { from?: string } | null)?.from;
    return <Navigate to={from ?? "/app/overview"} replace />;
  }

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(password);
      navigate("/app/overview", { replace: true });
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
    <div className="bg-grid flex min-h-dvh flex-col">
      <div className="mx-auto flex w-full max-w-md flex-1 flex-col px-4 py-6">
        <div className="flex items-center justify-between">
          <Logo size={36} />
          <LanguageSwitch />
        </div>
        <form onSubmit={submit} className="glow mt-16 rounded-2xl border border-line bg-surface p-6">
          <h1 className="text-xl font-bold">{t("login.title")}</h1>
          <label className="mt-5 block text-sm text-muted" htmlFor="password">
            {t("login.password")}
          </label>
          <input
            id="password"
            type="password"
            autoComplete="current-password"
            autoFocus
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="mt-1 w-full rounded-xl border border-line bg-surface2 px-3 py-2.5 text-base outline-none focus:border-accent"
          />
          {error && (
            <p className="mt-3 rounded-xl border border-danger/40 bg-danger/10 p-2.5 text-sm" role="alert">
              {error}
            </p>
          )}
          <Button type="submit" disabled={busy || !password} className="mt-5 w-full">
            {t("login.submit")}
          </Button>
          <p className="mt-4 text-xs text-muted">{t("login.forgot")}</p>
          {(insecure || (info && !info.https && insecure)) && (
            <p className="mt-3 rounded-xl border border-amber/30 bg-amber/10 p-2.5 text-xs text-amber">{t("login.httpWarning")}</p>
          )}
        </form>
        <div className="flex-1" />
        <Footer />
      </div>
    </div>
  );
}
