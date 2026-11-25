import { Link } from "react-router-dom";

import { StatusBadge } from "@/components/StatusBadge";
import { formatDate } from "@/lib/dates";

import { decimal } from "./fmt";
import type { Dashboard } from "./types";

const stat = (label: string, value: string | number, testId?: string) => (
  <div>
    <dt className="text-xs text-muted-foreground">{label}</dt>
    <dd className="text-xl font-semibold tabular-nums" data-testid={testId}>
      {value}
    </dd>
  </div>
);

export function AgingPanel({
  data,
  ids,
}: {
  data: Dashboard["aging"];
  ids: Record<string, string>;
}) {
  return (
    <div className="space-y-4" data-testid="aging">
      <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        {stat("Media (giorni)", decimal(data.mean_days), "aging-mean")}
        {stat("Mediana (giorni)", decimal(data.median_days), "aging-median")}
        {stat("Aperti", data.open, "aging-open")}
        {stat("Risolti", data.closed, "aging-closed")}
      </dl>
      {data.open_list.length > 0 && (
        <ul className="divide-y divide-border rounded-lg border border-border text-sm">
          {data.open_list.slice(0, 5).map((e) => (
            <li
              key={`${e.project}-${e.control}`}
              className="flex items-center justify-between gap-3 px-3 py-2"
            >
              <span>
                <Link
                  className="font-mono text-xs hover:underline"
                  to={ids[e.project] ? `/progetti/${ids[e.project]}` : "/progetti"}
                >
                  {e.project}
                </Link>{" "}
                <span className="font-mono font-semibold">{e.control}</span>
              </span>
              <span className="tabular-nums text-muted-foreground">
                dal {formatDate(e.start)} · {e.days} gg
              </span>
            </li>
          ))}
        </ul>
      )}
      <p className="text-xs text-muted-foreground">
        Un episodio nasce da un esito <strong>Non conforme</strong> e si chiude alla prima sessione
        successiva Conforme o N.A.; i «Da revisionare» non lo aprono né lo chiudono.
      </p>
    </div>
  );
}

export function EffortPanel({ rows }: { rows: Dashboard["effort"] }) {
  if (rows.length === 0)
    return <p className="text-sm text-muted-foreground">Nessuna sessione nel periodo.</p>;
  return (
    <div className="space-y-3">
      <table className="w-full text-sm" data-testid="effort">
        <caption className="sr-only">Sessioni e progetti per architetto nel periodo</caption>
        <thead className="text-left text-xs uppercase tracking-wide text-muted-foreground">
          <tr>
            <th scope="col" className="py-1.5">
              Architetto
            </th>
            <th scope="col" className="py-1.5 text-right">
              Sessioni
            </th>
            <th scope="col" className="py-1.5 text-right">
              Progetti seguiti
            </th>
            <th scope="col" className="py-1.5 text-right">
              Owner (attivi)
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border tabular-nums">
          {rows.map((e) => (
            <tr key={e.id ?? e.name}>
              <th scope="row" className="py-1.5 text-left font-normal">
                {e.name}
              </th>
              <td className="py-1.5 text-right">{e.sessions}</td>
              <td className="py-1.5 text-right">{e.projects}</td>
              <td className="py-1.5 text-right">{e.owned}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="text-xs text-muted-foreground">
        Indicatore di carico e presidio del team: non è una valutazione delle persone.
      </p>
    </div>
  );
}

export function DebtsBoardPanel({ data }: { data: Dashboard["debts_board"] }) {
  return (
    <div className="space-y-4" data-testid="debts-board">
      <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        {stat("Aperti", data.open, "debts-open")}
        {stat("Scaduti", data.overdue, "debts-overdue")}
        {stat("Creati nel periodo", data.created)}
        {stat("Chiusi nel periodo", data.closed)}
      </dl>
      <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
        <span className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
          Escalation Board (stato attuale)
        </span>
        <span className="inline-flex items-center gap-1">
          <StatusBadge status="IN_ATTESA" /> {data.board.IN_ATTESA}
        </span>
        <span className="inline-flex items-center gap-1">
          <StatusBadge status="APPROVATA_DEROGA" /> {data.board.APPROVATA_DEROGA}
        </span>
        <span className="inline-flex items-center gap-1">
          <StatusBadge status="RESPINTA" /> {data.board.RESPINTA}
        </span>
      </p>
      <Link to="/debiti" className="text-sm font-medium text-accent hover:underline">
        Apri scadenzario, debiti e decisioni Board
      </Link>
    </div>
  );
}
