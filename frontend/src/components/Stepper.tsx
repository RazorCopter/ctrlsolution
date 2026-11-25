import { Check } from "lucide-react";

import { cn } from "@/lib/utils";

export interface StepperStep {
  key: string;
  label: string;
  description?: string;
}

/** Avanzamento di un wizard: si può tornare ai passi già completati, mai saltare avanti. */
export function Stepper({
  steps,
  current,
  onSelect,
}: {
  steps: StepperStep[];
  current: number;
  onSelect?: (index: number) => void;
}) {
  return (
    <nav aria-label="Avanzamento censimento">
      <ol className="grid gap-2 sm:auto-cols-fr sm:grid-flow-col">
        {steps.map((step, index) => {
          const done = index < current;
          const active = index === current;
          return (
            <li key={step.key}>
              <button
                type="button"
                disabled={!done}
                onClick={() => onSelect?.(index)}
                aria-current={active ? "step" : undefined}
                className={cn(
                  "group flex w-full items-center gap-3 rounded-xl border px-3 py-2.5 text-left transition-colors",
                  active && "border-accent/50 bg-accent-subtle",
                  done && "border-border bg-card hover:bg-muted",
                  !active && !done && "border-border/60 bg-transparent opacity-70",
                )}
              >
                <span
                  className={cn(
                    "flex size-7 shrink-0 items-center justify-center rounded-full border text-xs font-semibold tabular-nums",
                    active && "border-accent bg-accent text-accent-foreground",
                    done && "border-ok/40 bg-ok-subtle text-ok",
                    !active && !done && "border-border text-muted-foreground",
                  )}
                >
                  {done ? <Check className="size-4" aria-hidden /> : index + 1}
                </span>
                <span className="min-w-0">
                  <span className="block truncate text-sm font-medium">{step.label}</span>
                  {step.description && (
                    <span className="hidden truncate text-xs text-muted-foreground lg:block">
                      {step.description}
                    </span>
                  )}
                </span>
              </button>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
