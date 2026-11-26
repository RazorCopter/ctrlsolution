import { ChevronRight } from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";

import { Select } from "@/components/Controls";
import { StatusBadge } from "@/components/StatusBadge";
import { EmptyState, ErrorState, LoadingState } from "@/components/UiState";
import { formatDate } from "@/lib/dates";
import { formatPercent } from "@/lib/format";
import { OUTCOME_META, OUTCOMES, SCOPE_LABEL, TONE_CLASSES } from "@/lib/sessions";
import { cn } from "@/lib/utils";

import { useMatrix } from "./queries";
import type { MatrixCell, ProjectDetail } from "./types";
import { OutcomeBadge } from "./ui";

interface Peek {
  code: string;
  title: string;
  seq: number;
  date: string | null;
  cell: MatrixCell;
}

/**
 * Dettaglio della cella sotto il puntatore o il focus. È un pannello *in flusso* (altezza
 * riservata), non un tooltip fluttuante: in una griglia fitta qualunque overlay coprirebbe le
 * celle vicine, proprio quelle che si stanno confrontando.
 */
function PeekPanel({ peek }: { peek: Peek | null }) {
  return (
    <div
      role="status"
      aria-live="polite"
      data-testid="matrix-peek"
      className="min-h-[5.5rem] rounded-xl border border-border bg-card px-4 py-3 text-sm"
    >
      {peek ? (
        <div className="space-y-1.5">
          <p className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <span className="font-mono font-semibold">{peek.code}</span>
            <span className="text-muted-foreground">
              sessione #{peek.seq} · {formatDate(peek.date)}
            </span>
            <OutcomeBadge outcome={peek.cell.outcome} />
            {peek.cell.changed && (
              <span className="text-xs font-medium text-accent">
                Cambiato rispetto alla sessione precedente
              </span>
            )}
          </p>
          <p className={peek.cell.note ? "" : "text-muted-foreground"}>
            {peek.cell.note || "Nessuna nota per questo esito."}
          </p>
        </div>
      ) : (
        <p className="text-muted-foreground">
          Passa il mouse su una cella, o raggiungila con la tastiera, per leggere esito e nota. Fai
          clic per aprire la sessione su quel controllo.
        </p>
      )}
    </div>
  );
}
export function MatrixTab({ project }: { project: ProjectDetail }) {
  const matrix = useMatrix(project.id);
  const navigate = useNavigate();
  const [scope, setScope] = useState("");
  const [onlyChanged, setOnlyChanged] = useState(false);
  const [open, setOpen] = useState<Set<string>>(new Set());
  const [peek, setPeek] = useState<Peek | null>(null);

  const controls = useMemo(() => {
    if (!matrix.data) return [];
    return matrix.data.controls.filter((control) => {
      if (scope && control.scope !== scope) return false;
      if (onlyChanged) {
        return matrix.data.sessions.some((s) => matrix.data.cells[control.code]?.[s.id]?.changed);
      }
      return true;
    });
  }, [matrix.data, scope, onlyChanged]);

  if (matrix.isLoading) return <LoadingState rows={8} />;
  if (matrix.isError || !matrix.data) return <ErrorState title="Impossibile caricare la matrice" />;
  const data = matrix.data;
  if (data.sessions.length === 0)
    return (
      <EmptyState
        title="Nessuna sessione"
        detail="La matrice mostra gli esiti per controllo e sessione: pianifica una verifica dalla tab Sessioni."
      />
    );

  const show = (
    control: { code: string; title: string },
    s: { seq: number; date: string | null },
    cell: MatrixCell,
  ) => setPeek({ code: control.code, title: control.title, seq: s.seq, date: s.date, cell });

  const openSession = (sessionId: string, code?: string) =>
    navigate(`/progetti/${project.id}/sessioni/${sessionId}${code ? `?focus=${code}` : ""}`);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-3 rounded-xl border border-border bg-card p-3">
        <label className="flex items-center gap-2 text-sm">
          Ambito
          <Select
            value={scope}
            onChange={(e) => setScope(e.target.value)}
            aria-label="Filtra per ambito"
          >
            <option value="">Tutti</option>
            {Object.entries(SCOPE_LABEL).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            className="size-4 accent-accent"
            checked={onlyChanged}
            onChange={(e) => setOnlyChanged(e.target.checked)}
          />
          Solo controlli con variazioni
        </label>
        <ul
          className="ml-auto flex flex-wrap items-center gap-2 text-xs"
          aria-label="Legenda esiti"
        >
          {OUTCOMES.map((outcome) => {
            const meta = OUTCOME_META[outcome];
            return (
              <li
                key={outcome}
                className={cn(
                  "inline-flex items-center gap-1 rounded-full border px-2 py-0.5",
                  TONE_CLASSES[meta.tone],
                )}
              >
                <meta.icon className="size-3.5" aria-hidden />
                <span className="font-semibold" aria-hidden>
                  {meta.short}
                </span>
                {meta.label}
              </li>
            );
          })}
          <li className="inline-flex items-center gap-1.5 text-muted-foreground">
            <span className="size-2 rounded-full bg-accent" aria-hidden /> Cambiato
          </li>
          <li className="inline-flex items-center gap-1.5 text-muted-foreground">
            <span
              className="h-3.5 w-5 rounded border border-dashed border-muted-foreground"
              aria-hidden
            />
            Pianificata
          </li>
        </ul>
      </div>

      <PeekPanel peek={peek} />

      <div
        className="max-h-[70vh] overflow-auto rounded-xl border border-border bg-card"
        role="region"
        aria-label="Matrice controlli per sessione: scorri con le frecce o il tasto Tab"
        tabIndex={0}
      >
        <table className="w-full border-separate border-spacing-0 text-sm" data-testid="matrix">
          <thead>
            <tr>
              <th
                scope="col"
                className="sticky left-0 top-0 z-20 min-w-[16rem] border-b border-border bg-muted px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-muted-foreground sm:min-w-[22rem]"
              >
                Controllo
              </th>
              {data.sessions.map((s) => (
                <th
                  key={s.id}
                  scope="col"
                  className="sticky top-0 z-10 min-w-[6.5rem] border-b border-border bg-muted px-2 py-2 text-center"
                >
                  <button
                    type="button"
                    onClick={() => openSession(s.id)}
                    className={cn(
                      "ease-out-soft w-full rounded-lg border px-2 py-1.5 text-center transition-colors duration-fast hover:bg-background",
                      s.status === "PIANIFICATA"
                        ? "border-dashed border-muted-foreground/60"
                        : "border-transparent",
                    )}
                    aria-label={`Apri la sessione ${s.seq}, ${s.status === "PIANIFICATA" ? "pianificata" : "eseguita"} il ${formatDate(s.date)}`}
                  >
                    <span className="block text-sm font-semibold normal-case tracking-normal">
                      #{s.seq}
                    </span>
                    <span className="block text-2xs font-normal normal-case tracking-normal text-muted-foreground">
                      {formatDate(s.date)}
                    </span>
                    <span className="mt-0.5 block text-2xs font-normal uppercase tracking-wider text-muted-foreground">
                      {s.status === "PIANIFICATA" ? "Pianificata" : "Eseguita"}
                    </span>
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {controls.map((control) => {
              const expanded = open.has(control.code);
              return (
                <tr key={control.code} className={cn(!control.applicable && "bg-muted/30")}>
                  <th
                    scope="row"
                    className="sticky left-0 z-[5] border-b border-border bg-card px-4 py-2.5 text-left align-top font-normal"
                  >
                    <div className="flex items-start gap-2">
                      <button
                        type="button"
                        aria-expanded={expanded}
                        aria-label={`${expanded ? "Comprimi" : "Espandi"} il testo di ${control.code}`}
                        onClick={() =>
                          setOpen((current) => {
                            const next = new Set(current);
                            if (next.has(control.code)) next.delete(control.code);
                            else next.add(control.code);
                            return next;
                          })
                        }
                        className="ease-out-soft mt-0.5 rounded p-0.5 text-muted-foreground transition-colors duration-fast hover:text-foreground"
                      >
                        <ChevronRight
                          className={cn("size-4 transition-transform", expanded && "rotate-90")}
                          aria-hidden
                        />
                      </button>
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="break-all font-mono text-xs font-semibold tabular-nums text-muted-foreground">
                            {control.code}
                          </span>
                          <StatusBadge status={control.priority} />
                        </div>
                        <p className="mt-0.5 break-words text-sm font-medium">{control.title}</p>
                        <p className="text-xs text-muted-foreground">
                          {SCOPE_LABEL[control.scope] ?? control.scope}
                          {!control.applicable && " · non applicabile"}
                        </p>
                        {expanded && (
                          <div className="mt-2 max-w-md space-y-1.5 text-xs leading-5 text-muted-foreground">
                            <p>{control.full_text}</p>
                            {control.na_reason && (
                              <p>
                                <strong className="text-foreground">Motivo NA:</strong>{" "}
                                {control.na_reason}
                              </p>
                            )}
                          </div>
                        )}
                      </div>
                    </div>
                  </th>
                  {data.sessions.map((s) => {
                    const cell = data.cells[control.code]?.[s.id];
                    return (
                      <td
                        key={s.id}
                        className={cn(
                          "border-b border-border px-2 py-2.5 text-center align-top",
                          s.status === "PIANIFICATA" && "bg-muted/20",
                        )}
                      >
                        {cell ? (
                          <button
                            type="button"
                            data-testid={`cell-${control.code}-${s.seq}`}
                            data-outcome={cell.outcome}
                            aria-label={`${control.code} sessione ${s.seq}: ${OUTCOME_META[cell.outcome].label}${cell.changed ? ", cambiato" : ""}`}
                            onClick={() => openSession(s.id, control.code)}
                            onMouseEnter={() => show(control, s, cell)}
                            onFocus={() => show(control, s, cell)}
                            className={cn(
                              "ease-out-soft relative inline-flex h-9 min-w-[3.5rem] items-center justify-center gap-1 rounded-lg border px-1.5 text-2xs font-semibold transition-opacity duration-fast hover:opacity-80",
                              TONE_CLASSES[OUTCOME_META[cell.outcome].tone],
                              s.status === "PIANIFICATA" && "border-dashed",
                            )}
                          >
                            {(() => {
                              const Icon = OUTCOME_META[cell.outcome].icon;
                              return <Icon className="size-3.5 shrink-0" aria-hidden />;
                            })()}
                            {/* sigla oltre al colore: l'esito non deve dipendere dalla sola tinta */}
                            {/* `text-foreground`: a 11px il colore di tono non raggiunge il
                                contrasto AA sullo sfondo tenue (verificato da axe). Il tono
                                resta su icona, bordo e sfondo. */}
                            <span className="text-foreground" aria-hidden>
                              {OUTCOME_META[cell.outcome].short}
                            </span>
                            {cell.changed && (
                              <span
                                className="absolute -right-1 -top-1 size-2.5 rounded-full border-2 border-card bg-accent"
                                aria-hidden
                              />
                            )}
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
              );
            })}
          </tbody>
          <tfoot>
            <tr>
              <th
                scope="row"
                className="sticky bottom-0 left-0 z-[15] border-t border-border bg-muted px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-muted-foreground"
              >
                IAA della sessione
              </th>
              {data.sessions.map((s) => (
                <td
                  key={s.id}
                  className="sticky bottom-0 z-10 border-t border-border bg-muted px-2 py-3 text-center text-sm font-semibold tabular-nums"
                >
                  {s.iaa ? (
                    formatPercent(s.iaa, 1)
                  ) : (
                    <span className="font-normal text-muted-foreground">–</span>
                  )}
                </td>
              ))}
            </tr>
          </tfoot>
        </table>
      </div>
      {controls.length === 0 && <EmptyState title="Nessun controllo con questi filtri" />}
    </div>
  );
}
