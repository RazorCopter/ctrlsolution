import { useState } from "react";

import { StatusBadge } from "@/components/StatusBadge";
import { SCOPE_LABEL } from "@/lib/sessions";

import type { CriticalControl } from "./types";
import { pct } from "./fmt";

/**
 * Controlli critici: (Non conformi + Da revisionare) / progetti con il controllo applicabile.
 * Si scrive sempre lo split, mai «non conformi» per un valore che include i Da revisionare (A5).
 */
export function CriticalControls({ rows }: { rows: CriticalControl[] }) {
  const [all, setAll] = useState(false);
  const shown = (all ? rows : rows.slice(0, 6)).filter((r) => r.applicable > 0);
  if (rows.length === 0)
    return <p className="text-sm text-muted-foreground">Nessun dato per i filtri scelti.</p>;
  return (
    <div className="space-y-4">
      <ol className="space-y-4" data-testid="critical-controls">
        {shown.map((c) => {
          const nc = (c.non_conformi / c.applicable) * 100;
          const dr = (c.da_revisionare / c.applicable) * 100;
          return (
            <li key={c.code} data-testid={`critical-${c.code}`}>
              <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
                <p className="min-w-0 text-sm">
                  <span className="font-mono font-semibold">{c.code}</span>{" "}
                  <span className="text-muted-foreground">{c.title}</span>
                </p>
                <p className="text-sm tabular-nums">
                  <strong data-testid={`critical-${c.code}-count`}>
                    {c.critical} su {c.applicable}
                  </strong>{" "}
                  <span className="text-muted-foreground">({pct(c.critical_pct, 1)})</span>
                </p>
              </div>
              <div
                className="mt-1.5 flex h-2.5 overflow-hidden rounded-full bg-muted"
                role="img"
                aria-label={`${c.code}: ${c.non_conformi} non conformi, ${c.da_revisionare} da revisionare su ${c.applicable} progetti applicabili`}
              >
                <span className="bg-danger" style={{ width: `${nc}%` }} />
                <span className="bg-warn" style={{ width: `${dr}%` }} />
              </div>
              <p className="mt-1 flex flex-wrap items-center gap-x-3 text-xs text-muted-foreground">
                <span>
                  <span
                    className="mr-1 inline-block size-2 rounded-full bg-danger align-middle"
                    aria-hidden
                  />
                  {c.non_conformi} non conformi
                </span>
                <span>
                  <span
                    className="mr-1 inline-block size-2 rounded-full bg-warn align-middle"
                    aria-hidden
                  />
                  {c.da_revisionare} da revisionare
                </span>
                <span>{c.not_applicable} N.A.</span>
                <span>{c.projects} progetti</span>
                <StatusBadge status={c.priority} />
                <span>{SCOPE_LABEL[c.scope] ?? c.scope}</span>
              </p>
            </li>
          );
        })}
      </ol>
      {rows.length > 6 && (
        <button
          type="button"
          className="text-xs font-medium text-accent hover:underline"
          onClick={() => setAll((v) => !v)}
        >
          {all ? "Mostra solo i primi 6" : `Mostra tutti i ${rows.length} controlli`}
        </button>
      )}
      <p className="text-xs text-muted-foreground">
        Criticità = non conformi + da revisionare, sui soli progetti in cui il controllo è
        applicabile (N.A. esclusi).
      </p>
    </div>
  );
}
