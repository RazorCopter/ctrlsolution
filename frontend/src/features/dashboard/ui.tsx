import { AlertTriangle, ChevronRight } from "lucide-react";
import type { ReactNode } from "react";

import { HelpDot } from "@/components/Hint";
import { TONE_CLASSES, type Tone } from "@/lib/sessions";
import { cn } from "@/lib/utils";

import type { Readiness, TrendPoint } from "./types";

export function Panel({
  title,
  help,
  action,
  children,
  className,
  id,
}: {
  title: string;
  help?: ReactNode;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
  id?: string;
}) {
  return (
    <section
      id={id}
      aria-label={title}
      className={cn("rounded-xl border border-border bg-card p-5", className)}
    >
      <div className="mb-4 flex items-center justify-between gap-3">
        <h2 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-widest text-muted-foreground">
          {title}
          {help && (
            <HelpDot label={title} side="right" className="size-4">
              {help}
            </HelpDot>
          )}
        </h2>
        {action}
      </div>
      {children}
    </section>
  );
}

/**
 * Sparkline del trend IAA: **solo dati reali** (gli stessi punti del grafico grande, nessuna
 * serie sintetica). Decorativa per i lettori di schermo — il valore e la variazione sono già
 * nel testo della card, e il trend completo ha un grafico con tabella equivalente più sotto.
 */
function Sparkline({ points }: { points: TrendPoint[] }) {
  const values = points
    .map((p) => (p.iaa === null ? null : Number.parseFloat(p.iaa)))
    .filter((v): v is number => v !== null && Number.isFinite(v));
  // Con un solo rilevamento non c'è andamento da disegnare: si dichiara, invece di lasciare
  // un vuoto muto nella card o di inventare una seconda misura.
  if (values.length < 2)
    return (
      <p className="text-xs leading-snug text-muted-foreground">
        Andamento non disponibile: un solo rilevamento nel periodo.
      </p>
    );

  const w = 180;
  const h = 40;
  const lo = Math.min(...values);
  const hi = Math.max(...values);
  const span = hi - lo || 1;
  const x = (i: number) => (i / (values.length - 1)) * w;
  const y = (v: number) => h - 2 - ((v - lo) / span) * (h - 4);
  const line = values
    .map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`)
    .join(" ");
  const area = `${line} L${w},${h} L0,${h} Z`;
  const last = values[values.length - 1] ?? lo;

  return (
    <svg
      viewBox={`0 0 ${w} ${h}`}
      className="h-10 w-full overflow-visible"
      preserveAspectRatio="none"
      aria-hidden
      focusable="false"
    >
      <path d={area} fill="hsl(var(--accent))" fillOpacity="0.12" />
      <path
        d={line}
        fill="none"
        stroke="hsl(var(--accent))"
        strokeWidth="1.75"
        strokeLinecap="round"
        strokeLinejoin="round"
        vectorEffect="non-scaling-stroke"
      />
      <circle cx={w} cy={y(last)} r="2.5" fill="hsl(var(--accent))" />
    </svg>
  );
}

/** Barra sottile di proporzione: accompagna un valore, non lo sostituisce. */
export function MiniBar({
  value,
  tone = "accent",
  label,
}: {
  value: number | null;
  tone?: "accent" | Tone;
  label: string;
}) {
  const pct = value === null ? 0 : Math.max(0, Math.min(100, value));
  return (
    <div
      className="h-1.5 w-full overflow-hidden rounded-full bg-muted"
      role="img"
      aria-label={label}
    >
      <div
        className={cn(
          "ease-out-soft h-full rounded-full transition-[width] duration-slow",
          tone === "accent" && "bg-accent",
          tone === "ok" && "bg-ok",
          tone === "warn" && "bg-warn",
          tone === "danger" && "bg-danger",
        )}
        style={{ width: `${pct}%` }}
      />
    </div>
  );
}

/**
 * Card principale del cruscotto: un solo valore domina la schermata. Più larga e alta dei tile,
 * con sparkline dai punti reali del trend e i dati di secondo piano (ponderato, completezza) in
 * un incavo, così restano consultabili senza competere col valore.
 */
export function HeroKpi({
  label,
  help,
  value,
  delta,
  periodLabel,
  trend,
  footnotes,
  action,
  testId,
}: {
  label: string;
  help: ReactNode;
  value: ReactNode;
  delta?: ReactNode;
  periodLabel: string;
  trend: TrendPoint[];
  footnotes: { label: string; value: ReactNode }[];
  action?: ReactNode;
  testId: string;
}) {
  return (
    <article
      data-testid={testId}
      className="flex h-full min-w-0 flex-col justify-between gap-4 rounded-xl border border-border bg-elevated p-5 shadow-subtle"
    >
      <div className="min-w-0">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            {label}
          </h2>
          <HelpDot label={label} side="top" offset={26}>
            {help}
          </HelpDot>
        </div>
        <p
          className="mt-2 text-[2.75rem] font-semibold tabular-nums leading-none tracking-tight"
          data-testid={`${testId}-value`}
        >
          {value}
        </p>
        {delta && (
          <p className="mt-2 text-sm text-muted-foreground">
            <span className="font-medium text-foreground" data-testid={`${testId}-delta`}>
              {delta}
            </span>{" "}
            {periodLabel}
          </p>
        )}
      </div>

      <Sparkline points={trend} />

      <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-border bg-border">
        {footnotes.map((note) => (
          <div key={note.label} className="bg-sunken px-3 py-2">
            <dt className="text-[11px] uppercase tracking-wide text-muted-foreground">
              {note.label}
            </dt>
            <dd className="mt-0.5 text-sm font-medium tabular-nums">{note.value}</dd>
          </div>
        ))}
      </dl>
      {action}
    </article>
  );
}

/**
 * Tile KPI compatto: etichetta con «?», valore, riga di dettaglio; cliccabile se ha un
 * drill-down. Non impone la propria altezza ai vicini — gli avvisi stanno su una riga di
 * testo, non in un riquadro che allunga tutta la griglia.
 */
export function Tile({
  label,
  help,
  value,
  sub,
  tone = "neutral",
  onSelect,
  selected = false,
  testId,
  children,
}: {
  label: string;
  help: ReactNode;
  value: ReactNode;
  sub?: ReactNode;
  tone?: Tone | "neutral";
  onSelect?: () => void;
  selected?: boolean;
  testId: string;
  children?: ReactNode;
}) {
  return (
    <article
      data-testid={testId}
      className={cn(
        "ease-out-soft flex min-w-0 flex-col rounded-xl border bg-card p-4 transition-colors duration-fast",
        selected ? "border-accent ring-1 ring-accent/40" : "border-border",
        onSelect && !selected && "hover:border-accent/50",
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
          {label}
        </h2>
        <HelpDot label={label} side="top" offset={26}>
          {help}
        </HelpDot>
      </div>
      <p
        className={cn(
          "mt-1.5 text-[1.75rem] font-semibold tabular-nums leading-none tracking-tight",
          tone === "danger" && "text-danger",
          tone === "warn" && "text-warn",
          tone === "ok" && "text-ok",
        )}
        data-testid={`${testId}-value`}
      >
        {value}
      </p>
      {sub && <div className="mt-1.5 text-xs leading-snug text-muted-foreground">{sub}</div>}
      {children}
      {onSelect && (
        <button
          type="button"
          aria-pressed={selected}
          aria-label={`Dettaglio: ${label}`}
          onClick={onSelect}
          className="mt-auto inline-flex w-fit items-center gap-0.5 pt-2 text-xs font-medium text-accent hover:underline"
        >
          Dettaglio <ChevronRight className="size-3.5" aria-hidden />
        </button>
      )}
    </article>
  );
}

/**
 * Avvertenza persistente dentro un tile, su una riga: segnala un dato mancante senza
 * trasformarsi in un riquadro che impone l'altezza a tutta la riga della griglia.
 */
export function TileWarning({ children, testId }: { children: ReactNode; testId?: string }) {
  return (
    <p
      role="note"
      data-testid={testId}
      className="mt-1.5 flex items-start gap-1.5 text-xs font-medium leading-snug text-warn"
    >
      <AlertTriangle className="mt-px size-3.5 shrink-0" aria-hidden />
      <span>{children}</span>
    </p>
  );
}

const READINESS: Record<Readiness, { label: string; tone: Tone }> = {
  ROSSO: { label: "Rosso", tone: "danger" },
  ARANCIONE: { label: "Arancione", tone: "warn" },
  VERDE: { label: "Verde", tone: "ok" },
};

export function ReadinessChip({ state }: { state: Readiness }) {
  const meta = READINESS[state];
  return (
    <span
      data-testid={`readiness-${state}`}
      className={cn(
        "inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2 py-0.5 text-xs font-medium",
        TONE_CLASSES[meta.tone],
      )}
    >
      <span className="size-2 rounded-full bg-current" aria-hidden />
      {meta.label}
    </span>
  );
}

export function Alert({ children, testId }: { children: ReactNode; testId?: string }) {
  return (
    <p
      role="note"
      data-testid={testId}
      className="mt-3 flex items-start gap-2 rounded-lg border border-warn/40 bg-warn-subtle px-3 py-2 text-xs font-medium text-warn"
    >
      <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden />
      <span>{children}</span>
    </p>
  );
}
