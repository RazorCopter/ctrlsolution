import { useState } from "react";

import { SCOPE_LABEL } from "@/lib/sessions";
import { cn } from "@/lib/utils";

import type { Dashboard } from "./types";
import { pct } from "./fmt";

function Bars({
  rows,
  testId,
}: {
  rows: { key: string; label: string; value: string | null; note?: string }[];
  testId: string;
}) {
  return (
    <ul className="space-y-3" data-testid={testId}>
      {rows.map((r) => {
        const width = r.value === null ? 0 : Math.max(0, Math.min(100, Number.parseFloat(r.value)));
        return (
          <li
            key={r.key}
            className="grid grid-cols-[minmax(7rem,12rem)_1fr_4.5rem] items-center gap-3 text-sm"
          >
            <span className="min-w-0 truncate" title={r.label}>
              {r.label}
              {r.note && <span className="ml-1.5 text-xs text-muted-foreground">{r.note}</span>}
            </span>
            <span className="h-2.5 overflow-hidden rounded-full bg-muted" aria-hidden>
              <span
                className="block h-full rounded-full bg-accent"
                style={{ width: `${width}%` }}
              />
            </span>
            <strong className="text-right tabular-nums" data-testid={`${testId}-${r.key}`}>
              {pct(r.value)}
            </strong>
          </li>
        );
      })}
    </ul>
  );
}

type Mode = "office" | "architect" | "scope";

/** IAA per Ufficio, Architetto o Ambito: barre con il valore scritto (e dati leggibili da screen reader). */
export function Breakdowns({ data }: { data: Dashboard }) {
  const [mode, setMode] = useState<Mode>("office");
  const groups = (list: Dashboard["by_office"]) =>
    [...list]
      .sort((a, b) => Number.parseFloat(b.iaa ?? "-1") - Number.parseFloat(a.iaa ?? "-1"))
      .map((g) => ({
        key: g.name,
        label: g.name,
        value: g.iaa,
        note: `${g.projects} ${g.projects === 1 ? "progetto" : "progetti"}`,
      }));
  const rows =
    mode === "office"
      ? groups(data.by_office)
      : mode === "architect"
        ? groups(data.by_architect)
        : Object.entries(data.by_scope).map(([scope, value]) => ({
            key: scope,
            label: SCOPE_LABEL[scope] ?? scope,
            value,
          }));
  return (
    <div className="space-y-4">
      <div
        role="tablist"
        aria-label="Raggruppamento"
        className="inline-flex rounded-lg border border-border p-0.5 text-xs"
      >
        {(
          [
            ["office", "Ufficio"],
            ["architect", "Architetto"],
            ["scope", "Ambito"],
          ] as [Mode, string][]
        ).map(([value, label]) => (
          <button
            key={value}
            type="button"
            role="tab"
            aria-selected={mode === value}
            onClick={() => setMode(value)}
            className={cn(
              "rounded-md px-3 py-1.5 font-medium",
              mode === value
                ? "bg-accent-subtle text-accent"
                : "text-muted-foreground hover:text-foreground",
            )}
          >
            {label}
          </button>
        ))}
      </div>
      {rows.length === 0 ? (
        <p className="text-sm text-muted-foreground">Nessun dato per i filtri scelti.</p>
      ) : (
        <Bars rows={rows} testId={`bars-${mode}`} />
      )}
      <p className="text-xs text-muted-foreground">
        Media semplice degli IAA di progetto. Ufficio e architetto sono quelli dell&apos;ultima
        sessione eseguita.
        {mode === "scope" && " Per ambito: IAA ristretto ai controlli dell'ambito."}
      </p>
    </div>
  );
}
