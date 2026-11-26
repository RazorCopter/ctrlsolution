import { FileText, Loader2, RotateCcw } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { Button, Input, Select } from "@/components/Controls";
import { DownloadLink } from "@/components/DownloadLink";
import { FilterBar, PageHeader } from "@/components/PageHeader";
import { EmptyState, ErrorState, LoadingState } from "@/components/UiState";
import { useSession } from "@/features/auth/session";
import { ApiError } from "@/lib/api";
import { formatDate } from "@/lib/dates";
import { cn } from "@/lib/utils";

import { ReportDetailsDialog } from "./ReportDetailsDialog";
import { ReportStatusBadge } from "./ReportStatus";
import { KIND_LABEL, formatBytes, formatDateTime, formatPages } from "./lib";
import { useRenderAgain, useReports } from "./queries";
import type { Report, ReportListFilters } from "./types";

const NO_FILTERS: ReportListFilters = {
  kind: "",
  status: "",
  generatedFrom: "",
  generatedTo: "",
  mine: false,
};

function RowActions({ report }: { report: Report }) {
  const again = useRenderAgain();
  const failed = report.status !== "READY";
  const label = failed ? "Riprova rendering" : "Renderizza di nuovo";
  const message = again.error
    ? again.error instanceof ApiError
      ? again.error.problem.detail || again.error.problem.title
      : "Operazione non riuscita. Riprova tra poco."
    : again.data
      ? again.data.status === "READY"
        ? "✓ Nuovo PDF generato."
        : "✕ Rendering non riuscito: lo snapshot è conservato, puoi riprovare."
      : "";
  return (
    <div className="flex flex-col items-end gap-1.5">
      <div className="flex flex-wrap justify-end gap-1.5">
        {report.can_download && (
          <DownloadLink path={`/reports/${report.id}/download`} icon={FileText}>
            Scarica
          </DownloadLink>
        )}
        <ReportDetailsDialog id={report.id} title={report.title} />
        <Button
          type="button"
          variant="secondary"
          disabled={again.isPending}
          onClick={() => !again.isPending && again.mutate(report.id)}
          aria-label={`${label}: ${report.title}`}
        >
          {again.isPending ? (
            <>
              <Loader2 className="size-4 animate-spin" aria-hidden /> Generazione PDF…
            </>
          ) : (
            <>
              <RotateCcw className="size-4" aria-hidden /> {label}
            </>
          )}
        </Button>
      </div>
      <p
        role="status"
        aria-live="polite"
        className="min-h-4 max-w-[16rem] break-words text-right text-xs text-muted-foreground"
      >
        {message}
      </p>
    </div>
  );
}

/** Storico dei report PDF: un riga per snapshot, con lo stato dell'ultimo rendering. */
export function ReportsPage() {
  const { session } = useSession();
  const [filters, setFilters] = useState<ReportListFilters>(NO_FILTERS);
  const query = useReports(filters, session?.id);
  const rows = query.data?.pages.flatMap((p) => p.results) ?? [];
  const set = <K extends keyof ReportListFilters>(key: K, value: ReportListFilters[K]) =>
    setFilters((current) => ({ ...current, [key]: value }));
  const active = JSON.stringify(filters) !== JSON.stringify(NO_FILTERS);

  return (
    <section className="space-y-6">
      <PageHeader
        eyebrow="Report"
        title="Report PDF"
        description="Storico dei report generati. Ogni report conserva lo snapshot dei dati: scaricarlo o rigenerarlo non cambia i numeri."
      />
      <FilterBar label="Filtri dei report">
        <label className="space-y-1 text-xs font-medium text-muted-foreground">
          Tipo
          <Select
            value={filters.kind}
            onChange={(event) => set("kind", event.target.value)}
            className="block text-foreground"
          >
            <option value="">Tutti</option>
            <option value="portfolio">Portafoglio</option>
            <option value="project">Scheda progetto</option>
          </Select>
        </label>
        <label className="space-y-1 text-xs font-medium text-muted-foreground">
          Stato
          <Select
            value={filters.status}
            onChange={(event) => set("status", event.target.value)}
            className="block text-foreground"
          >
            <option value="">Tutti</option>
            <option value="READY">Pronto</option>
            <option value="FAILED">Errore</option>
            <option value="NONE">Nessun PDF</option>
          </Select>
        </label>
        <label className="space-y-1 text-xs font-medium text-muted-foreground">
          Generato dal
          <Input
            type="date"
            value={filters.generatedFrom}
            onChange={(event) => set("generatedFrom", event.target.value)}
            className="block text-foreground"
          />
        </label>
        <label className="space-y-1 text-xs font-medium text-muted-foreground">
          Generato al
          <Input
            type="date"
            value={filters.generatedTo}
            onChange={(event) => set("generatedTo", event.target.value)}
            className="block text-foreground"
          />
        </label>
        <label className="flex items-center gap-2 pt-4 text-sm">
          <Input
            type="checkbox"
            checked={filters.mine}
            onChange={(event) => set("mine", event.target.checked)}
          />
          Solo i miei
        </label>
        {active && (
          <Button type="button" variant="secondary" onClick={() => setFilters(NO_FILTERS)}>
            Azzera filtri
          </Button>
        )}
      </FilterBar>

      {query.isLoading && <LoadingState rows={6} />}
      {query.isError && (
        <ErrorState
          title="Impossibile caricare i report"
          action={
            <Button type="button" variant="secondary" onClick={() => void query.refetch()}>
              Riprova
            </Button>
          }
        />
      )}
      {query.data && rows.length === 0 && (
        <EmptyState
          title={active ? "Nessun report con questi filtri" : "Nessun report generato"}
          detail="Genera un report di portafoglio dalla Panoramica o una scheda dalla pagina di un progetto."
        />
      )}
      {rows.length > 0 && (
        <div
          className="overflow-auto rounded-xl border border-border bg-card"
          role="region"
          aria-label="Storico dei report PDF"
          tabIndex={0}
        >
          <table className="w-full min-w-[60rem] text-left text-sm" data-testid="reports-table">
            <caption className="sr-only">Report PDF generati, dal più recente</caption>
            <thead className="sticky top-0 z-10 border-b border-border bg-sunken text-2xs uppercase tracking-wide text-muted-foreground">
              <tr>
                {[
                  "Report",
                  "Tipo",
                  "Stato",
                  "Riferimento",
                  "Generato",
                  "Pagine",
                  "Dimensione",
                  "Azioni",
                ].map((h) => (
                  <th
                    key={h}
                    scope="col"
                    className={cn(
                      "px-3 py-2.5 font-medium",
                      h === "Azioni" && "text-right",
                      (h === "Pagine" || h === "Dimensione") && "whitespace-nowrap",
                    )}
                  >
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border align-top">
              {rows.map((r) => (
                <tr
                  key={r.id}
                  data-testid="report-row"
                  data-status={r.status}
                  className="ease-out-soft transition-colors duration-fast hover:bg-elevated"
                >
                  <td className="max-w-[18rem] px-3 py-3">
                    <p className="break-words font-medium">{r.title}</p>
                    {r.project && (
                      <Link
                        to={`/progetti/${r.project.id}`}
                        className="ease-out-soft mt-0.5 inline-block rounded font-mono text-xs text-accent transition-colors duration-fast hover:underline"
                      >
                        {r.project.code}
                      </Link>
                    )}
                  </td>
                  <td className="px-3 py-3">{KIND_LABEL[r.kind]}</td>
                  <td className="whitespace-nowrap px-3 py-3">
                    <ReportStatusBadge status={r.status} />
                    {r.files_count > 1 && (
                      <p className="mt-1 text-xs tabular-nums text-muted-foreground">
                        {r.files_count} rendering
                      </p>
                    )}
                  </td>
                  <td className="whitespace-nowrap px-3 py-3 text-xs">
                    <p className="font-medium tabular-nums text-foreground">
                      {formatDate(r.as_of)}
                    </p>
                    <p className="tabular-nums text-muted-foreground">
                      dal {formatDate(r.date_from)}
                    </p>
                    {r.historical && (
                      <p className="mt-1 inline-block rounded-full bg-warn-subtle px-1.5 py-0.5 font-medium text-warn">
                        ◆ storico
                      </p>
                    )}
                  </td>
                  <td className="px-3 py-3 text-xs">
                    <p className="whitespace-nowrap tabular-nums">
                      {formatDateTime(r.generated_at)}
                    </p>
                    <p className="max-w-[12rem] break-words text-muted-foreground">
                      {r.generated_by.name || "—"}
                    </p>
                  </td>
                  <td className="whitespace-nowrap px-3 py-3 tabular-nums">
                    {formatPages(r.pages)}
                  </td>
                  <td className="whitespace-nowrap px-3 py-3 tabular-nums">
                    {formatBytes(r.bytes)}
                  </td>
                  <td className="px-3 py-3">
                    <RowActions report={r} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {query.hasNextPage && (
        <div className="flex justify-center">
          <Button
            type="button"
            variant="secondary"
            disabled={query.isFetchingNextPage}
            onClick={() => void query.fetchNextPage()}
          >
            {query.isFetchingNextPage ? "Caricamento…" : "Carica altri report"}
          </Button>
        </div>
      )}
    </section>
  );
}
