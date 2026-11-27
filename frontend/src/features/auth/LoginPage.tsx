import { Button, Input } from "@/components/Controls";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { ArrowRight, Eye, EyeOff, Loader2, LockKeyhole, ShieldCheck } from "lucide-react";

import { useSession } from "@/features/auth/session";
import { ApiError } from "@/lib/api";
import { APP_VERSION } from "@/lib/version";

interface Credentials {
  username: string;
  password: string;
}

/**
 * Accesso. Il pannello di sinistra è l'unico punto dell'app che usa i token di marchio
 * (`brand`): resta navy in entrambi i temi, perché un marchio non si inverte. Il pannello del
 * modulo usa invece i token semantici e segue il tema, così il tema chiaro è curato e non un
 * negativo del tema scuro.
 */
export function LoginPage() {
  const { t } = useTranslation();
  const { signIn } = useSession();
  const [error, setError] = useState<string | null>(null);
  const [showPassword, setShowPassword] = useState(false);
  const {
    register,
    handleSubmit,
    formState: { isSubmitting },
  } = useForm<Credentials>({ defaultValues: { username: "", password: "" } });

  const onSubmit = handleSubmit(async ({ username, password }) => {
    setError(null);
    try {
      await signIn(username, password);
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? (caught.problem.detail ?? t("auth.invalidCredentials"))
          : t("errors.network"),
      );
    }
  });

  return (
    <main className="min-h-screen bg-background text-foreground lg:grid lg:grid-cols-[minmax(0,1fr)_minmax(460px,0.85fr)]">
      <section className="relative flex min-h-[320px] flex-col overflow-hidden bg-brand px-7 py-8 text-brand-foreground sm:px-12 lg:min-h-screen lg:px-16 lg:py-12">
        {/*
          Reticolo isometrico: disegno a tratto, non un bagliore. Prima qui c'erano un
          gradiente radiale, una griglia con maschera e riquadri di vetro sovrapposti — tre
          effetti diversi che si contendevano la stessa area.
        */}
        <svg
          aria-hidden="true"
          viewBox="0 0 680 440"
          fill="none"
          className="pointer-events-none absolute -bottom-16 -right-20 hidden w-[min(72%,580px)] text-brand-line opacity-25 lg:block"
        >
          <g stroke="currentColor" strokeWidth="1.3">
            <path d="M55 320 292 182 543 324 305 462Z" />
            <path d="M55 275 292 137 543 279 305 417Z" />
            <path d="M55 230 292 92 543 234 305 372Z" />
            <path d="M55 230v90m237-228v90m251 52v90M305 372v90" />
            <path
              d="m119 193 236-137 192 109M95 348l204 115m-83-325 252 143M160 170l252 143M105 260l237 134m-205-154 237 134"
              opacity=".5"
            />
            <path d="M292 92V30m-22 13 22-13 22 13M543 234l55-32m-8-8 8 8-1 18" />
            <circle cx="292" cy="92" r="5" fill="currentColor" />
            <circle cx="543" cy="234" r="5" fill="currentColor" />
            <circle cx="55" cy="320" r="5" fill="currentColor" />
            <circle cx="305" cy="372" r="5" fill="currentColor" />
          </g>
        </svg>

        {/* I marchi stanno su schede bianche: entrambi i loghi hanno testo e sagoma navy e su
            fondo navy sparirebbero (IL-049). */}
        <div className="relative flex flex-wrap items-center gap-4">
          {/* Entrambi i marchi sono dimensionati per **altezza**, non per larghezza: i due file
              hanno rapporti d'aspetto diversi (~4,4:1 e ~4,3:1), quindi fissare la larghezza
              dell'uno e l'altezza dell'altro li faceva risultare di altezze diverse. */}
          <div className="rounded-xl bg-white px-4 py-3">
            <img src="/brand/logo-light.svg" alt={t("app.name")} className="h-9 w-auto sm:h-10" />
          </div>
          <div className="hidden h-10 w-px bg-brand-foreground/25 sm:block" />
          <div className="rounded-xl bg-white px-4 py-3">
            <img
              src="/banca-mediolanum.svg"
              alt="Banca Mediolanum"
              className="h-9 w-auto sm:h-10"
            />
          </div>
        </div>

        <div className="relative z-10 my-10 max-w-xl lg:my-auto">
          <p className="mb-4 text-xs font-semibold uppercase tracking-[0.22em] text-brand-line">
            {t("auth.workspace")}
          </p>
          <h1 className="text-4xl font-semibold leading-[1.1] tracking-tight sm:text-5xl">
            {t("auth.heroTitle")}
          </h1>
          <ul className="mt-8 flex flex-wrap gap-2 text-xs font-medium">
            {[t("auth.projectsLabel"), t("auth.sessionsLabel"), t("auth.indexLabel")].map(
              (label) => (
                <li
                  key={label}
                  className="rounded-full border border-brand-foreground/20 px-3 py-1.5 text-brand-foreground/85"
                >
                  {label}
                </li>
              ),
            )}
          </ul>
        </div>

        <p className="relative z-10 text-xs uppercase tracking-[0.16em] text-brand-foreground/60">
          {t("auth.heroFooter")}
        </p>
      </section>

      <section className="flex items-center justify-center bg-card px-6 py-12 sm:px-12 lg:px-14">
        <div className="w-full max-w-[400px]">
          <div className="mb-8 flex size-11 items-center justify-center rounded-xl bg-accent-subtle text-accent">
            <LockKeyhole className="size-5" aria-hidden />
          </div>
          <p className="mb-2 text-xs font-semibold uppercase tracking-[0.18em] text-accent">
            {t("auth.reservedArea")}
          </p>
          <h2 className="text-3xl font-semibold tracking-tight">{t("auth.welcome")}</h2>
          <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
            {t("auth.instructions")}
          </p>

          <form onSubmit={(event) => void onSubmit(event)} className="mt-8 space-y-5" noValidate>
            <div className="space-y-1.5">
              <label htmlFor="username" className="text-sm font-medium">
                {t("auth.username")}
              </label>
              <Input
                id="username"
                autoComplete="username"
                autoFocus
                aria-invalid={error !== null}
                className="h-11 w-full px-3.5"
                {...register("username", { required: true })}
              />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="password" className="text-sm font-medium">
                {t("auth.password")}
              </label>
              <div className="relative">
                <Input
                  id="password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
                  aria-invalid={error !== null}
                  className="h-11 w-full px-3.5 pr-12"
                  {...register("password", { required: true })}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  aria-label={t(showPassword ? "auth.hidePassword" : "auth.showPassword")}
                  aria-pressed={showPassword}
                  className="absolute inset-y-0 right-0 flex w-11 items-center justify-center rounded-md text-muted-foreground transition-colors duration-fast hover:text-foreground"
                >
                  {showPassword ? (
                    <EyeOff className="size-5" aria-hidden />
                  ) : (
                    <Eye className="size-5" aria-hidden />
                  )}
                </button>
              </div>
            </div>
            {error !== null && (
              <p
                role="alert"
                className="rounded-lg border border-danger/30 bg-danger-subtle px-3.5 py-2.5 text-sm font-medium text-danger"
              >
                {error}
              </p>
            )}
            <Button
              type="submit"
              variant="primary"
              disabled={isSubmitting}
              className="h-11 w-full text-sm font-semibold"
            >
              {isSubmitting ? <Loader2 className="size-4 animate-spin" aria-hidden /> : null}
              {t("auth.signIn")}
              {!isSubmitting && <ArrowRight className="ml-0.5 size-4" aria-hidden />}
            </Button>
          </form>

          <p className="mt-8 flex items-start gap-2 border-t border-border pt-5 text-xs leading-relaxed text-muted-foreground">
            <ShieldCheck className="mt-0.5 size-4 shrink-0 text-accent" aria-hidden />
            {t("auth.accessNote")}
          </p>
          <p className="mt-4 text-right font-mono text-[11px] text-muted-foreground/75">
            {t("app.name")} · v{APP_VERSION}
          </p>
        </div>
      </section>
    </main>
  );
}
