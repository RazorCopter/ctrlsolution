import type { ColumnDef } from "@tanstack/react-table";
import { useMemo } from "react";
import { useNavigate } from "react-router-dom";

import { DataTable } from "@/components/DataTable";
import { formatDate } from "@/lib/dates";

import type { RankingRow } from "./types";
import { pct } from "./fmt";
import { ReadinessChip } from "./ui";

const num = (v: string | null) => (v === null ? -1 : Number.parseFloat(v));

/** Ranking progetti dal peggiore: semaforo, ufficio, PM, architetto, ricicli, verifiche, IAA e IAA ponderato. */
export function RankingTable({ rows }: { rows: RankingRow[] }) {
  const navigate = useNavigate();
  const columns = useMemo<ColumnDef<RankingRow>[]>(
    () => [
      {
        id: "readiness",
        header: "Readiness",
        accessorFn: (r) => r.readiness.state,
        cell: ({ row: { original: r } }) => (
          <div>
            <ReadinessChip state={r.readiness.state} />
            {r.readiness.reasons[0] && (
              <span
                className="mt-0.5 block max-w-44 truncate text-2xs text-muted-foreground"
                title={r.readiness.reasons.join("; ")}
              >
                {r.readiness.reasons[0]}
              </span>
            )}
          </div>
        ),
      },
      {
        id: "project",
        header: "Progetto",
        accessorFn: (r) => r.code,
        cell: ({ row: { original: r } }) => (
          <span className="block max-w-56">
            <span className="font-mono text-xs">{r.code}</span>
            <span className="block truncate font-medium" title={r.name}>
              {r.name}
            </span>
          </span>
        ),
      },
      {
        accessorKey: "office",
        header: "Ufficio",
        cell: (c) => (
          <span className="block max-w-40 truncate" title={c.getValue<string>()}>
            {c.getValue<string>()}
          </span>
        ),
      },
      {
        accessorKey: "pm",
        header: "PM",
        cell: (c) => c.getValue<string>() || <span className="text-warn">da completare</span>,
      },
      {
        accessorKey: "architect",
        header: "Architetto",
        cell: (c) => <span className="block max-w-36 truncate">{c.getValue<string>() || "–"}</span>,
      },
      {
        accessorKey: "ricicli",
        header: "Ricicli",
        meta: {},
        cell: (c) => <span className="tabular-nums">{c.getValue<number>()}</span>,
      },
      {
        id: "last",
        header: "Ultima",
        accessorFn: (r) => r.last_date ?? "",
        cell: ({ row: { original: r } }) => formatDate(r.last_date),
      },
      {
        id: "next",
        header: "Prossima",
        accessorFn: (r) => r.next_date ?? "",
        cell: ({ row: { original: r } }) => formatDate(r.next_date),
      },
      {
        id: "iaa",
        header: "IAA",
        accessorFn: (r) => num(r.iaa),
        cell: ({ row: { original: r } }) => (
          <span className="font-semibold tabular-nums">{pct(r.iaa)}</span>
        ),
      },
      {
        id: "weighted",
        header: "IAA pond.",
        accessorFn: (r) => num(r.iaa_weighted),
        cell: ({ row: { original: r } }) => (
          <span className="tabular-nums">{pct(r.iaa_weighted)}</span>
        ),
      },
      {
        id: "blocking",
        header: "Bloccanti aperti",
        accessorFn: (r) => r.blocking_open,
        cell: ({ row: { original: r } }) => (
          <span className="tabular-nums">
            {r.blocking_open}
            {r.blocking_non_conformi > 0 && (
              <span className="text-xs text-muted-foreground"> ({r.blocking_non_conformi} NC)</span>
            )}
          </span>
        ),
      },
    ],
    [],
  );
  return (
    <div data-testid="ranking">
      <DataTable
        data={rows}
        columns={columns}
        emptyLabel="Nessun progetto nel perimetro."
        rowHeight={56}
        onRowClick={(r) => navigate(`/progetti/${r.id}`)}
      />
    </div>
  );
}
