import { useMemo, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { ColumnDef } from "@tanstack/react-table";

import { DataTable } from "@/components/DataTable";
import { FilterBar, PageHeader } from "@/components/PageHeader";
import { StatusBadge } from "@/components/StatusBadge";
import { ErrorState, LoadingState } from "@/components/UiState";
import { api } from "@/lib/api";
import { useList } from "@/lib/useList";

interface Batch {
  id: string;
  source_filename: string;
  status: string;
  as_of: string;
  applied_at: string | null;
  report: { projects?: number; anomalies_total?: number };
}
interface Anomaly {
  id: string;
  sheet: string;
  cell: string;
  rule: string;
  severity: string;
  message: string;
  proposed_fix: string;
  decision: string;
  decision_note: string;
  version: number;
}

const DECISIONS = [
  { value: "", label: "Da decidere" },
  { value: "ACCETTA", label: "Accetta" },
  { value: "RIFIUTA", label: "Rifiuta" },
  { value: "MODIFICA", label: "Modifica" },
];

export function ImportPage() {
  const queryClient = useQueryClient();
  const batches = useList<Batch>("batches", "/imports/batches");
  const anomalies = useList<Anomaly>("anomalies", "/imports/anomalies");
  const [rule, setRule] = useState("");
  const [severity, setSeverity] = useState("");
  const [onlyPending, setOnlyPending] = useState(false);

  const decide = useMutation({
    mutationFn: ({ row, decision }: { row: Anomaly; decision: string }) =>
      api.patch<Anomaly>(`/imports/anomalies/${row.id}`, {
        decision,
        expected_version: row.version,
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["anomalies"] }),
  });

  const rules = useMemo(
    () => [...new Set((anomalies.data ?? []).map((a) => a.rule))].sort(),
    [anomalies.data],
  );
  const rows = (anomalies.data ?? []).filter(
    (a) =>
      (!rule || a.rule === rule) &&
      (!severity || a.severity === severity) &&
      (!onlyPending || a.decision === ""),
  );

  const columns: ColumnDef<Anomaly>[] = [
    {
      accessorKey: "rule",
      header: "Regola",
      cell: (c) => <span className="font-mono">{c.getValue<string>()}</span>,
    },
    {
      accessorKey: "severity",
      header: "Gravità",
      cell: (c) => <StatusBadge status={c.getValue<string>()} />,
    },
    { accessorKey: "sheet", header: "Sheet" },
    {
      accessorKey: "cell",
      header: "Cella",
      cell: (c) => (
        <span className="block max-w-40 truncate font-mono">{c.getValue<string>()}</span>
      ),
    },
    {
      accessorKey: "message",
      header: "Messaggio",
      cell: (c) => <span className="block max-w-xl whitespace-normal">{c.getValue<string>()}</span>,
    },
    {
      accessorKey: "proposed_fix",
      header: "Correzione proposta",
      cell: (c) => (
        <span className="block max-w-sm whitespace-normal">{c.getValue<string>() || "-"}</span>
      ),
    },
    {
      id: "decision",
      header: "Decisione",
      cell: ({ row }) => (
        <select
          aria-label={`Decisione per ${row.original.rule} ${row.original.sheet}`}
          className="rounded-md border border-input bg-background px-2 py-1"
          value={row.original.decision}
          disabled={decide.isPending}
          onChange={(event) => decide.mutate({ row: row.original, decision: event.target.value })}
        >
          {DECISIONS.map((d) => (
            <option key={d.value} value={d.value}>
              {d.label}
            </option>
          ))}
        </select>
      ),
    },
  ];

  const last = batches.data?.[0];
  return (
    <section className="space-y-6">
      <PageHeader
        eyebrow="Configurazione"
        title="Import Excel"
        description={
          last
            ? `Ultimo import: ${last.source_filename} (${last.status}) · ${last.report.projects ?? 0} progetti · ${last.report.anomalies_total ?? 0} anomalie. L'import si lancia con il comando import_controlli_xlsx; upload e anteprima da interfaccia arrivano con M2.`
            : "Nessun import eseguito. Usa il comando manage.py import_controlli_xlsx."
        }
      />
      <FilterBar label="Filtri anomalie">
        <label className="flex items-center gap-2 text-sm">
          Regola
          <select
            className="rounded-md border border-input bg-background px-2 py-1.5"
            value={rule}
            onChange={(e) => setRule(e.target.value)}
          >
            <option value="">Tutte</option>
            {rules.map((r) => (
              <option key={r} value={r}>
                {r}
              </option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-2 text-sm">
          Gravità
          <select
            className="rounded-md border border-input bg-background px-2 py-1.5"
            value={severity}
            onChange={(e) => setSeverity(e.target.value)}
          >
            <option value="">Tutte</option>
            <option value="ERROR">Errore</option>
            <option value="WARNING">Attenzione</option>
            <option value="INFO">Info</option>
          </select>
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={onlyPending}
            onChange={(e) => setOnlyPending(e.target.checked)}
          />
          Solo da decidere
        </label>
        <span className="ml-auto text-sm text-muted-foreground">{rows.length} anomalie</span>
      </FilterBar>
      {anomalies.isLoading && <LoadingState />}
      {anomalies.isError && <ErrorState title="Impossibile caricare le anomalie" />}
      {decide.isError && (
        <ErrorState title="Decisione non salvata" detail="Ricarica la pagina e riprova." />
      )}
      {anomalies.data && (
        <DataTable
          data={rows}
          columns={columns}
          emptyLabel="Nessuna anomalia con questi filtri."
          rowHeight={56}
        />
      )}
    </section>
  );
}
