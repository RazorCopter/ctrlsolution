import { CalendarClock, GitCommitHorizontal } from "lucide-react";
import type { ReactNode } from "react";

import { Hint } from "@/components/Hint";
import { formatDate, relativeDays } from "@/lib/dates";
import { formatPercent } from "@/lib/format";
import {
  NEXT_VERIFICATION_META,
  OUTCOME_META,
  OUTCOMES,
  TONE_CLASSES,
  type Outcome,
} from "@/lib/sessions";
import { cn } from "@/lib/utils";

import type { NextVerification } from "./types";

/** Esito con icona + testo (mai solo colore). */
export function OutcomeBadge({
  outcome,
  compact = false,
  className,
}: {
  outcome: Outcome;
  compact?: boolean;
  className?: string;
}) {
  const meta = OUTCOME_META[outcome];
  const Icon = meta.icon;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 whitespace-nowrap rounded-full border px-2 py-0.5 text-xs font-medium",
        TONE_CLASSES[meta.tone],
        className,
      )}
    >
      <Icon className="size-3.5" aria-hidden />
      {compact ? meta.short : meta.label}
    </span>
  );
}

/** Marker «cambiato rispetto alla sessione precedente» (R2). */
export function ChangedMarker({ previous }: { previous: Outcome | null }) {
  return (
    <span
      className="inline-flex items-center gap-1 rounded-full border border-accent/40 bg-accent-subtle px-2 py-0.5 text-xs font-medium text-accent"
      data-testid="changed-marker"
    >
      <GitCommitHorizontal className="size-3.5" aria-hidden />
      Cambiato{previous ? ` (era ${OUTCOME_META[previous].label.toLowerCase()})` : ""}
    </span>
  );
}

export function NextVerificationChip({
  value,
  className,
  side = "top",
  compact = false,
}: {
  value: NextVerification;
  className?: string;
  side?: "top" | "bottom" | "left" | "right";
  /** Per le tabelle: solo data e distanza, o lo stato se manca la verifica. */
  compact?: boolean;
}) {
  const meta = NEXT_VERIFICATION_META[value.state];
  const dated = value.date && value.state !== "NON_RICHIESTA";
  const text = dated
    ? compact && value.state === "OK"
      ? `${formatDate(value.date)} · ${relativeDays(value.date!)}`
      : `${meta.label}: ${formatDate(value.date)} (${relativeDays(value.date!)})`
    : meta.label;
  return (
    <Hint content={meta.help} side={side}>
      <span
        tabIndex={0}
        data-testid="next-verification"
        data-state={value.state}
        className={cn(
          "inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 py-1 text-xs font-medium",
          TONE_CLASSES[meta.tone],
          className,
        )}
      >
        <CalendarClock className="size-3.5" aria-hidden />
        {text}
      </span>
    </Hint>
  );
}

/** Anello dell'IAA: forma neutra (accento), nessuna soglia di colore inventata. */
export function IaaGauge({
  value,
  label = "IAA",
  size = 88,
}: {
  value: string | number | null;
  label?: string;
  size?: number;
}) {
  const percent = value === null ? null : Number(value);
  const radius = 36;
  const circumference = 2 * Math.PI * radius;
  const filled = percent === null ? 0 : Math.max(0, Math.min(100, percent)) / 100;
  return (
    <div
      className="relative shrink-0"
      style={{ width: size, height: size }}
      role="img"
      aria-label={
        percent === null ? `${label} non disponibile` : `${label} ${formatPercent(percent, 1)}`
      }
    >
      <svg viewBox="0 0 88 88" className="size-full -rotate-90" aria-hidden>
        <circle cx="44" cy="44" r={radius} fill="none" strokeWidth="8" className="stroke-muted" />
        {filled > 0 && (
          <circle
            cx="44"
            cy="44"
            r={radius}
            fill="none"
            strokeWidth="8"
            strokeLinecap="round"
            className="stroke-accent transition-[stroke-dasharray]"
            strokeDasharray={`${circumference * filled} ${circumference}`}
          />
        )}
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-base font-semibold tabular-nums leading-none">
          {percent === null ? "–" : formatPercent(percent, 1)}
        </span>
        <span className="mt-1 text-2xs font-medium uppercase tracking-widest text-muted-foreground">
          {label}
        </span>
      </div>
    </div>
  );
}

/** Barra a segmenti con la distribuzione degli esiti di una sessione. */
export function OutcomeBar({ counts }: { counts: Record<Outcome, number> }) {
  const total = OUTCOMES.reduce((sum, outcome) => sum + counts[outcome], 0);
  if (total === 0) return null;
  const color: Record<Outcome, string> = {
    CONFORME: "bg-ok",
    NON_CONFORME: "bg-danger",
    DA_REVISIONARE: "bg-warn",
    NON_APPLICABILE: "bg-muted-foreground/40",
  };
  return (
    <Hint
      content={
        <ul className="space-y-0.5">
          {OUTCOMES.map((outcome) => (
            <li key={outcome}>
              {OUTCOME_META[outcome].label}: <strong>{counts[outcome]}</strong>
            </li>
          ))}
        </ul>
      }
    >
      <div
        tabIndex={0}
        className="flex h-2 w-full min-w-24 overflow-hidden rounded-full bg-muted"
        role="img"
        aria-label={OUTCOMES.map((o) => `${OUTCOME_META[o].label} ${counts[o]}`).join(", ")}
      >
        {OUTCOMES.map((outcome) => (
          <span
            key={outcome}
            className={color[outcome]}
            style={{ width: `${(counts[outcome] / total) * 100}%` }}
          />
        ))}
      </div>
    </Hint>
  );
}

export function SectionCard({
  title,
  action,
  children,
  className,
}: {
  title: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={cn("rounded-xl border border-border bg-card p-5 shadow-subtle", className)}>
      <div className="mb-4 flex items-center justify-between gap-3">
        <h2 className="text-xs font-semibold uppercase tracking-widest text-muted-foreground">
          {title}
        </h2>
        {action}
      </div>
      {children}
    </section>
  );
}

export function DefinitionList({ items }: { items: [string, ReactNode][] }) {
  return (
    <dl className="grid grid-cols-[minmax(7rem,auto)_1fr] gap-x-6 gap-y-3 text-sm">
      {items.map(([term, description]) => (
        <div key={term} className="contents">
          <dt className="text-muted-foreground">{term}</dt>
          <dd className="min-w-0 break-words">{description ?? "–"}</dd>
        </div>
      ))}
    </dl>
  );
}
