import * as Dialog from "@radix-ui/react-dialog";
import { Info, X } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/Controls";
import { ErrorState, LoadingState } from "@/components/UiState";
import { formatDate } from "@/lib/dates";

import { KIND_LABEL, formatBytes, formatDateTime, formatPages } from "./lib";
import { useReportDetail } from "./queries";
import { ReportStatusBadge } from "./ReportStatus";
import type { ReportDetail, ReportFileInfo } from "./types";

const FILTER_NAMES: Record<string, string> = {
  preset: "Periodo",
  statuses: "Stati",
  offices: "Uffici",
  architects: "Architetti",
  scopes: "Ambiti",
  priorities: "Priorità",
};

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid gap-1 py-2 sm:grid-cols-[11rem_1fr] sm:gap-4">
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="min-w-0 break-words text-sm">{children}</dd>
    </div>
  );
}

function Hash({ value }: { value: string | null }) {
  return value ? <code className="break-all font-mono text-xs">{value}</code> : <>—</>;
}

function listValue(value: unknown): string {
  if (Array.isArray(value)) return value.length ? value.map(String).join(", ") : "tutti";
  return typeof value === "string" || typeof value === "number" ? String(value) : "—";
}

function Files({ files }: { files: ReportFileInfo[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-xs" data-testid="report-files">
        <caption className="sr-only">PDF generati da questo snapshot, dal più recente</caption>
        <thead className="text-muted-foreground">
          <tr>
            <th scope="col" className="py-1 pr-3 font-medium">
              Quando
            </th>
            <th scope="col" className="py-1 pr-3 font-medium">
              Stato
            </th>
            <th scope="col" className="py-1 pr-3 font-medium">
              Pagine / dimensione
            </th>
            <th scope="col" className="py-1 pr-3 font-medium">
              Renderer
            </th>
            <th scope="col" className="py-1 font-medium">
              SHA-256 / errore
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border align-top">
          {files.map((f) => (
            <tr key={f.id}>
              <td className="py-1.5 pr-3">{formatDateTime(f.created_at)}</td>
              <td className="py-1.5 pr-3">
                <ReportStatusBadge status={f.status} />
              </td>
              <td className="py-1.5 pr-3">
                {formatPages(f.pages)} · {formatBytes(f.bytes)}
              </td>
              <td className="py-1.5 pr-3">
                {f.renderer} {f.renderer_version}
              </td>
              <td className="py-1.5">
                {f.status === "READY" ? (
                  <Hash value={f.sha256} />
                ) : (
                  <span className="text-danger">{f.error}</span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Body({ report }: { report: ReportDetail }) {
  const filters = report.filters ?? {};
  return (
    <dl className="mt-4 divide-y divide-border" data-testid="report-details">
      <Row label="Report">
        {report.title} <span className="text-muted-foreground">({KIND_LABEL[report.kind]})</span>
      </Row>
      <Row label="Snapshot">
        <code className="break-all font-mono text-xs">{report.id}</code>
      </Row>
      <Row label="Data di riferimento">
        {formatDate(report.as_of)}
        {report.historical && (
          <span className="ml-2 rounded-full border border-warn/40 bg-warn-subtle px-2 py-0.5 text-xs text-warn">
            ◆ storico
          </span>
        )}
      </Row>
      <Row label="Periodo">
        dal {formatDate(report.date_from)} al {formatDate(report.as_of)}
      </Row>
      <Row label="Generato">
        {formatDateTime(report.generated_at)} da {report.generated_by.name || "—"}
      </Row>
      <Row label="Opzioni">
        {report.kind === "portfolio"
          ? report.options.include_project_appendix === false
            ? "Appendice A (schede progetto) non inclusa"
            : "Appendice A (schede progetto) inclusa"
          : "—"}
      </Row>
      {report.kind === "portfolio" && (
        <Row label="Filtri">
          <ul className="space-y-0.5">
            {Object.keys(FILTER_NAMES)
              .filter((key) => key in filters)
              .map((key) => (
                <li key={key}>
                  <span className="text-muted-foreground">{FILTER_NAMES[key]}:</span>{" "}
                  {listValue(filters[key])}
                </li>
              ))}
          </ul>
        </Row>
      )}
      <Row label="Parametri KPI">
        pesi {report.kpi_params.weight_blocking}/{report.kpi_params.weight_non_blocking} · readiness{" "}
        {report.kpi_params.readiness_days} gg · copertura {report.kpi_params.coverage_days} gg ·
        catalogo {report.catalog_versions.map((v) => v.code).join(", ")}
      </Row>
      <Row label="SHA-256 payload">
        <Hash value={report.payload_sha256} />
        <p
          className={report.payload_intact ? "mt-1 text-xs text-ok" : "mt-1 text-xs text-danger"}
          data-testid="payload-intact"
        >
          {report.payload_intact
            ? "✓ Snapshot integro: l'impronta coincide con i dati conservati."
            : "✕ L'impronta non coincide: lo snapshot è stato alterato."}
        </p>
      </Row>
      <Row label="Schema / generatore">
        {report.schema_version} / {report.generator_version}
      </Row>
      <Row label="PDF corrente">
        {report.ready_file ? (
          <>
            {formatPages(report.ready_file.pages)} · {formatBytes(report.ready_file.bytes)} ·{" "}
            {report.ready_file.renderer} {report.ready_file.renderer_version}
            <div className="mt-1">
              <Hash value={report.file_sha256} />
            </div>
            <p
              className={
                report.ready_file_intact ? "mt-1 text-xs text-ok" : "mt-1 text-xs text-danger"
              }
              data-testid="file-intact"
            >
              {report.ready_file_intact
                ? "✓ File verificato: l'impronta coincide con quella registrata."
                : "✕ File mancante o alterato: il download è bloccato. Usa «Renderizza di nuovo»."}
            </p>
          </>
        ) : (
          "Nessun PDF disponibile"
        )}
      </Row>
      <div className="py-3">
        <h3 className="mb-2 text-sm font-semibold">
          Storico dei rendering ({report.files.length})
        </h3>
        {report.files.length ? (
          <Files files={report.files} />
        ) : (
          <p className="text-sm text-muted-foreground">Nessun rendering eseguito.</p>
        )}
      </div>
    </dl>
  );
}

/** Dettagli e hash di un report (nessun payload JSON): apre la finestra con focus gestito da Radix. */
export function ReportDetailsDialog({ id, title }: { id: string; title: string }) {
  const [open, setOpen] = useState(false);
  const detail = useReportDetail(id, open);
  return (
    <Dialog.Root open={open} onOpenChange={setOpen}>
      <Dialog.Trigger asChild>
        <Button type="button" variant="secondary" aria-label={`Dettagli di ${title}`}>
          <Info className="size-4" aria-hidden /> Dettagli
        </Button>
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 animate-fade-in bg-black/50" />
        <Dialog.Content className="fixed left-1/2 top-1/2 z-50 max-h-[90dvh] w-[min(48rem,calc(100vw-2rem))] -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-xl border border-border bg-card p-6 shadow-raised">
          <div className="flex items-start justify-between gap-4">
            <div>
              <Dialog.Title className="text-lg font-semibold">Dettagli del report</Dialog.Title>
              <Dialog.Description className="mt-1 text-sm text-muted-foreground">
                Identificativi, impronte e storico dei PDF generati dallo stesso snapshot.
              </Dialog.Description>
            </div>
            <Dialog.Close asChild>
              <button type="button" aria-label="Chiudi" className="rounded p-1 hover:bg-muted">
                <X className="size-4" aria-hidden />
              </button>
            </Dialog.Close>
          </div>
          {detail.isLoading && <LoadingState rows={6} />}
          {detail.isError && <ErrorState title="Impossibile caricare i dettagli del report" />}
          {detail.data && <Body report={detail.data} />}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
