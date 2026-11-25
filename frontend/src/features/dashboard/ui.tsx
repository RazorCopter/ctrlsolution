import { AlertTriangle, ChevronRight } from "lucide-react";
import type { ReactNode } from "react";

import { HelpDot } from "@/components/Hint";
import { TONE_CLASSES, type Tone } from "@/lib/sessions";
import { cn } from "@/lib/utils";

import type { Readiness } from "./types";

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
      className={cn("rounded-xl border border-border bg-card p-5 shadow-subtle", className)}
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

/** Tile KPI: etichetta con «?», valore, riga di dettaglio; cliccabile se ha un drill-down. */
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
        "flex min-w-0 flex-col rounded-xl border bg-card p-4 shadow-subtle transition-colors",
        selected ? "border-accent ring-1 ring-accent/40" : "border-border",
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{label}</p>
        <HelpDot label={label} side="top" offset={26}>
          {help}
        </HelpDot>
      </div>
      <p
        className={cn(
          "mt-2 text-3xl font-semibold tabular-nums tracking-tight",
          tone === "danger" && "text-danger",
          tone === "warn" && "text-warn",
          tone === "ok" && "text-ok",
        )}
        data-testid={`${testId}-value`}
      >
        {value}
      </p>
      {sub && <div className="mt-1 text-xs text-muted-foreground">{sub}</div>}
      {children}
      {onSelect && (
        <button
          type="button"
          aria-pressed={selected}
          aria-label={`Dettaglio: ${label}`}
          onClick={onSelect}
          className="mt-3 inline-flex w-fit items-center gap-0.5 text-xs font-medium text-accent hover:underline"
        >
          Dettaglio <ChevronRight className="size-3.5" aria-hidden />
        </button>
      )}
    </article>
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
