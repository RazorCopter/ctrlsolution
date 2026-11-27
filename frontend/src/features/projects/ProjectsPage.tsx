import type { ColumnDef } from "@tanstack/react-table";
import { Plus } from "lucide-react";
import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { Input, Select } from "@/components/Controls";
import { DownloadLink } from "@/components/DownloadLink";
import { DataTable } from "@/components/DataTable";
import { FilterBar, PageHeader } from "@/components/PageHeader";
import { StatusBadge } from "@/components/StatusBadge";
import { ErrorState, LoadingState } from "@/components/UiState";
import { useSession } from "@/features/auth/session";
import { formatDate } from "@/lib/dates";
import { canCreateProjects, canExecuteSessions } from "@/lib/permissions";
import { useList } from "@/lib/useList";

import { PlanBatchDialog } from "./PlanBatchDialog";
import { missingProjectRowFields } from "./remediation";
import type { ProjectRow } from "./types";
import { NextVerificationChip } from "./ui";

const COLUMNS: ColumnDef<ProjectRow>[] = [
  {
    accessorKey: "code",
    header: "Codice",
    cell: (c) => (
      <span className="font-mono text-xs font-medium tabular-nums text-muted-foreground">
        {c.getValue<string>()}
      </span>
    ),
  },
  {
    accessorKey: "name",
    header: "Progetto",
    cell: (c) => {
      const missingCount = missingProjectRowFields(c.row.original).length;
      return (
        <div className="flex max-w-xs items-center gap-2">
          <span
            className="min-w-0 truncate font-medium text-foreground"
            title={c.getValue<string>()}
          >
            {c.getValue<string>()}
          </span>
          {missingCount > 0 && (
            <span
              data-testid="row-remediation-badge"
              title={`${missingCount} ${missingCount === 1 ? "campo obbligatorio mancante" : "campi obbligatori mancanti"}`}
              className="shrink-0 rounded-full border border-warn/40 bg-warn-subtle px-2 py-0.5 text-[11px] font-medium text-warn"
            >
              {missingCount} da bonificare
            </span>
          )}
        </div>
      );
    },
  },
  {
    accessorKey: "change_office_name",
    header: "Ufficio Change",
    cell: (c) => (
      <span className="block max-w-56 truncate" title={c.getValue<string | null>() ?? undefined}>
        {c.getValue<string | null>() ?? "-"}
      </span>
    ),
  },
  {
    accessorKey: "pm_name",
    header: "PM",
    cell: (c) =>
      c.getValue<string | null>() ?? <span className="text-muted-foreground">da completare</span>,
  },
  {
    accessorKey: "owner_name",
    header: "Architetto",
    cell: (c) => c.getValue<string | null>() ?? <span className="text-muted-foreground">-</span>,
  },
  {
    accessorKey: "status",
    header: "Stato",
    cell: (c) => <StatusBadge status={c.getValue<string>()} />,
  },
  {
    id: "last",
    header: "Ultima verifica",
    accessorFn: (row) => row.last_verification_date ?? "",
    cell: (c) => (
      <span className="whitespace-nowrap tabular-nums">
        {formatDate(c.row.original.last_verification_date)}
      </span>
    ),
  },
  {
    id: "next",
    header: "Prossima verifica",
    accessorFn: (row) => row.next_verification.date ?? "",
    cell: (c) => <NextVerificationChip value={c.row.original.next_verification} compact />,
  },
];

export function ProjectsPage() {
  const { session } = useSession();
  const navigate = useNavigate();
  const [showArchived, setShowArchived] = useState(false);
  const projects = useList<ProjectRow>(
    "projects",
    showArchived ? "/projects?archived=true" : "/projects",
  );
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("");
  const [onlyAlert, setOnlyAlert] = useState(false);
  const [onlyRemediation, setOnlyRemediation] = useState(false);

  // IL-024: progetti attivi senza prossima verifica valida, su cui l'utente può pianificare
  const candidates = useMemo(
    () =>
      (projects.data ?? []).filter(
        (p) => p.status === "ATTIVO" && ["MANCANTE", "SCADUTA"].includes(p.next_verification.state),
      ),
    [projects.data],
  );

  const rows = useMemo(() => {
    const needle = query.trim().toLocaleLowerCase("it");
    return (projects.data ?? []).filter((p) => {
      if (status && p.status !== status) return false;
      if (onlyAlert && !["MANCANTE", "SCADUTA"].includes(p.next_verification.state)) return false;
      if (onlyRemediation && missingProjectRowFields(p).length === 0) return false;
      return (
        !needle ||
        `${p.code} ${p.name} ${p.change_office_name ?? ""} ${p.pm_name ?? ""} ${p.owner_name ?? ""}`
          .toLocaleLowerCase("it")
          .includes(needle)
      );
    });
  }, [projects.data, query, status, onlyAlert, onlyRemediation]);

  return (
    <section className="space-y-6">
      <PageHeader
        eyebrow="Controlli"
        title="Progetti"
        description="Portafoglio dei progetti sotto controllo di aderenza architetturale. Apri un progetto per vedere matrice e sessioni."
        actions={
          <>
            <DownloadLink path={`/projects/export${status ? `?status=${status}` : ""}`}>
              Esporta Excel
            </DownloadLink>
            {canExecuteSessions(session) && <PlanBatchDialog candidates={candidates} />}
            {canCreateProjects(session) && (
              <Link
                to="/progetti/nuovo"
                className="inline-flex min-h-9 items-center gap-2 rounded-md bg-accent px-4 py-2 text-sm font-medium text-accent-foreground transition-colors hover:bg-accent/85"
              >
                <Plus className="size-4" aria-hidden /> Nuovo progetto
              </Link>
            )}
          </>
        }
      />
      <FilterBar label="Filtri progetti">
        <Input
          type="search"
          aria-label="Cerca un progetto"
          placeholder="Cerca codice, nome, ufficio, PM…"
          className="w-full sm:w-80"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <label className="flex items-center gap-2 text-sm">
          Stato
          <Select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">Tutti</option>
            <option value="ATTIVO">Attivo</option>
            <option value="BOZZA">Bozza</option>
            <option value="SOSPESO">Sospeso</option>
            <option value="IN_CHIUSURA">In chiusura</option>
            <option value="CHIUSO">Chiuso</option>
          </Select>
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            className="size-4 accent-accent"
            checked={onlyAlert}
            onChange={(e) => setOnlyAlert(e.target.checked)}
          />
          Solo senza prossima verifica
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            className="size-4 accent-accent"
            checked={onlyRemediation}
            onChange={(e) => setOnlyRemediation(e.target.checked)}
          />
          Solo da bonificare
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            className="size-4 accent-accent"
            checked={showArchived}
            onChange={(e) => setShowArchived(e.target.checked)}
          />
          Mostra solo archiviati
        </label>
        <span className="ml-auto text-sm text-muted-foreground" aria-live="polite">
          {rows.length} {rows.length === 1 ? "progetto" : "progetti"}
        </span>
      </FilterBar>
      {projects.isLoading && <LoadingState />}
      {projects.isError && <ErrorState title="Impossibile caricare i progetti" />}
      {projects.data && (
        <DataTable
          data={rows}
          columns={COLUMNS}
          emptyLabel="Nessun progetto con questi filtri."
          onRowClick={(row) => navigate(`/progetti/${row.id}`)}
          rowHeight={52}
          fitWidth
        />
      )}
    </section>
  );
}
