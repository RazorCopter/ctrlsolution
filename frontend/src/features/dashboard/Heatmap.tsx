import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { OUTCOME_META, OUTCOMES, TONE_CLASSES } from "@/lib/sessions";
import { cn } from "@/lib/utils";

import { OutcomeBadge } from "@/features/projects/ui";
import type { Dashboard } from "./types";

interface Peek {
  project: string;
  control: string;
  outcome: Dashboard["heatmap"]["cells"][string][string];
}

/** Heatmap controlli × progetti (ultimo esito). Il dettaglio è in un pannello fisso; la cella apre la sessione. */
export function Heatmap({
  data,
  names,
}: {
  data: Dashboard["heatmap"];
  names: Record<string, string>;
}) {
  const navigate = useNavigate();
  const [peek, setPeek] = useState<Peek | null>(null);
  if (data.projects.length === 0)
    return <p className="text-sm text-muted-foreground">Nessun progetto con sessioni eseguite.</p>;
  return (
    <div className="space-y-3">
      <ul className="flex flex-wrap gap-2 text-xs" aria-label="Legenda esiti">
        {OUTCOMES.map((o) => {
          const meta = OUTCOME_META[o];
          return (
            <li
              key={o}
              className={cn(
                "inline-flex items-center gap-1 rounded-full border px-2 py-0.5",
                TONE_CLASSES[meta.tone],
              )}
            >
              <meta.icon className="size-3.5" aria-hidden /> {meta.label}
            </li>
          );
        })}
      </ul>
      <div
        role="status"
        aria-live="polite"
        data-testid="heatmap-peek"
        className="min-h-[3.5rem] rounded-lg border border-border bg-background px-4 py-2.5 text-sm"
      >
        {peek ? (
          <p className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <span className="font-mono font-semibold">{peek.control}</span>
            <span className="text-muted-foreground">{data.titles[peek.control]}</span>
            <span className="font-mono">{peek.project}</span>
            <span className="text-muted-foreground">{names[peek.project]}</span>
            <OutcomeBadge outcome={peek.outcome} />
          </p>
        ) : (
          <p className="text-muted-foreground">
            Passa su una cella (o raggiungila con la tastiera) per leggere progetto, controllo ed
            esito; il clic apre la sessione.
          </p>
        )}
      </div>
      <div
        className="overflow-auto rounded-lg border border-border"
        role="region"
        aria-label="Heatmap controlli per progetto"
        tabIndex={0}
      >
        <table className="border-separate border-spacing-0 text-xs" data-testid="heatmap">
          <thead>
            <tr>
              <th scope="col" className="sticky left-0 z-10 bg-muted px-3 py-2 text-left">
                Controllo
              </th>
              {data.projects.map((code) => (
                <th
                  key={code}
                  scope="col"
                  className="bg-muted px-1 py-2 text-center font-mono font-medium"
                  title={`${code} · ${names[code] ?? ""}`}
                >
                  <span aria-hidden>{code.slice(-3)}</span>
                  <span className="sr-only">{code}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.controls.map((control) => (
              <tr key={control}>
                <th
                  scope="row"
                  className="sticky left-0 z-10 border-t border-border bg-card px-3 py-1 text-left font-mono font-semibold"
                >
                  {control}
                </th>
                {data.projects.map((code) => {
                  const outcome = data.cells[code]?.[control];
                  return (
                    <td key={code} className="border-t border-border p-0.5 text-center">
                      {outcome ? (
                        <button
                          type="button"
                          data-testid={`hm-${control}-${code}`}
                          data-outcome={outcome}
                          aria-label={`${control}, ${code}: ${OUTCOME_META[outcome].label}`}
                          onMouseEnter={() => setPeek({ project: code, control, outcome })}
                          onFocus={() => setPeek({ project: code, control, outcome })}
                          onClick={() =>
                            navigate(
                              `/progetti/${data.project_ids[code]}/sessioni/${data.sessions[code]}?focus=${control}`,
                            )
                          }
                          className={cn(
                            "inline-flex size-7 items-center justify-center rounded-md border",
                            TONE_CLASSES[OUTCOME_META[outcome].tone],
                          )}
                        >
                          {(() => {
                            const Icon = OUTCOME_META[outcome].icon;
                            return <Icon className="size-3.5" aria-hidden />;
                          })()}
                        </button>
                      ) : (
                        <span className="text-muted-foreground" aria-label="Nessun esito">
                          –
                        </span>
                      )}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
