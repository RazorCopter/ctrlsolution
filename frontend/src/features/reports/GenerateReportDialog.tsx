import * as Dialog from "@radix-ui/react-dialog";
import { FileText, Loader2, RotateCcw, TriangleAlert } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";

import { Button } from "@/components/Controls";
import { DownloadLink } from "@/components/DownloadLink";
import { ApiError } from "@/lib/api";

import { HISTORICAL_TEXT, HISTORICAL_TITLE, failureMessage, formatBytes, formatPages } from "./lib";
import { useGenerateReport, useRenderAgain } from "./queries";
import type { ReportDetail } from "./types";

function apiMessage(error: unknown): string {
  if (error instanceof ApiError) {
    const fields = error.problem.errors?.map((e) => e.messaggio).join(" ");
    return fields || error.problem.detail || error.problem.title;
  }
  return "Impossibile contattare il server. Riprova tra poco.";
}

export function HistoricalNotice() {
  return (
    <div
      role="note"
      data-testid="historical-notice"
      className="flex gap-3 rounded-lg border border-warn/40 bg-warn-subtle p-3 text-sm text-warn"
    >
      <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div>
        <p className="font-semibold">{HISTORICAL_TITLE}</p>
        <p className="mt-1 text-foreground/80">{HISTORICAL_TEXT}</p>
      </div>
    </div>
  );
}

/**
 * Finestra di generazione di un report PDF (portafoglio o scheda progetto).
 * Flusso sincrono: POST /reports -> snapshot + PDF; se il PDF fallisce lo snapshot resta e si può
 * "Riprovare il rendering" (POST /reports/:id/render) senza ricalcolare nulla.
 */
export function GenerateReportDialog({
  triggerLabel,
  title,
  description,
  body,
  historical,
  disabled,
  children,
}: {
  triggerLabel: string;
  title: string;
  description: string;
  /** Corpo della richiesta, già pronto (vedi `buildPortfolioRequest` / `buildProjectRequest`). */
  body: Record<string, unknown>;
  historical: boolean;
  disabled?: boolean;
  /** Riepilogo e opzioni specifiche del tipo di report. */
  children: ReactNode;
}) {
  const [open, setOpen] = useState(false);
  const generate = useGenerateReport();
  const again = useRenderAgain();
  const pending = generate.isPending || again.isPending;
  const current: ReportDetail | undefined = again.data ?? generate.data;
  const error = again.error ?? generate.error;

  function onOpenChange(value: boolean) {
    if (!value && pending) return; // generazione in corso: la finestra non si chiude per errore
    if (value) {
      generate.reset();
      again.reset();
    }
    setOpen(value);
  }

  function submit() {
    if (pending) return; // nessun doppio invio
    generate.mutate(body);
  }

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Trigger asChild>
        <Button type="button" variant="secondary" disabled={disabled}>
          <FileText className="size-4" aria-hidden /> {triggerLabel}
        </Button>
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 animate-fade-in bg-black/50" />
        <Dialog.Content
          aria-busy={pending}
          onEscapeKeyDown={(event) => pending && event.preventDefault()}
          onInteractOutside={(event) => pending && event.preventDefault()}
          className="fixed left-1/2 top-1/2 z-50 max-h-[90dvh] w-[min(36rem,calc(100vw-2rem))] -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-xl border border-border bg-card p-6 shadow-raised"
        >
          <Dialog.Title className="text-lg font-semibold">{title}</Dialog.Title>
          <Dialog.Description className="mt-1 text-sm text-muted-foreground">
            {description}
          </Dialog.Description>

          {current ? (
            <Outcome
              report={current}
              pending={again.isPending}
              error={again.error}
              onRetry={() => !pending && again.mutate(current.id)}
              onClose={() => onOpenChange(false)}
            />
          ) : (
            <div className="mt-5 space-y-4">
              {children}
              {historical && <HistoricalNotice />}
              {error && (
                <p role="alert" data-testid="report-error" className="text-sm text-danger">
                  {apiMessage(error)}
                </p>
              )}
              <div className="flex justify-end gap-2 pt-2">
                <Dialog.Close asChild>
                  <Button type="button" variant="secondary" disabled={pending}>
                    Annulla
                  </Button>
                </Dialog.Close>
                <Button type="button" variant="primary" onClick={submit} disabled={pending}>
                  {pending ? (
                    <>
                      <Loader2 className="size-4 animate-spin" aria-hidden /> Generazione PDF…
                    </>
                  ) : (
                    "Genera PDF"
                  )}
                </Button>
              </div>
            </div>
          )}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

function Outcome({
  report,
  pending,
  error,
  onRetry,
  onClose,
}: {
  report: ReportDetail;
  pending: boolean;
  error: unknown;
  onRetry: () => void;
  onClose: () => void;
}) {
  if (report.status === "READY") {
    return (
      <div className="mt-5 space-y-4">
        <div
          role="status"
          data-testid="report-ready"
          className="rounded-lg border border-ok/30 bg-ok-subtle p-4 text-sm text-ok"
        >
          <p className="font-semibold">✓ Report generato</p>
          <p className="mt-1 break-words text-foreground/80">
            {report.title} — <span className="tabular-nums">{formatPages(report.pages)}</span>,{" "}
            <span className="tabular-nums">{formatBytes(report.bytes)}</span>.
          </p>
        </div>
        <div className="flex flex-wrap justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>
            Chiudi
          </Button>
          <Link
            to="/report"
            onClick={onClose}
            className="ease-out-soft inline-flex min-h-9 items-center rounded-md border border-input bg-background px-3 py-2 text-sm font-medium transition-colors duration-fast hover:bg-muted"
          >
            Vai ai report
          </Link>
          <DownloadLink path={`/reports/${report.id}/download`} icon={FileText}>
            Scarica PDF
          </DownloadLink>
        </div>
      </div>
    );
  }
  return (
    <div className="mt-5 space-y-4">
      <div
        role="alert"
        data-testid="report-failed"
        className="rounded-lg border border-danger/30 bg-danger-subtle p-4 text-sm text-danger"
      >
        <p className="font-semibold">✕ Generazione del PDF non riuscita</p>
        <p className="mt-1 text-foreground/80">{failureMessage(report.latest_file?.error)}</p>
        {error != null && <p className="mt-2">{apiMessage(error)}</p>}
      </div>
      <div className="flex flex-wrap justify-end gap-2">
        <Button type="button" variant="secondary" onClick={onClose} disabled={pending}>
          Chiudi
        </Button>
        <Link
          to="/report"
          onClick={onClose}
          className="ease-out-soft inline-flex min-h-9 items-center rounded-md border border-input bg-background px-3 py-2 text-sm font-medium transition-colors duration-fast hover:bg-muted"
        >
          Vai ai report
        </Link>
        <Button type="button" variant="primary" onClick={onRetry} disabled={pending}>
          {pending ? (
            <>
              <Loader2 className="size-4 animate-spin" aria-hidden /> Generazione PDF…
            </>
          ) : (
            <>
              <RotateCcw className="size-4" aria-hidden /> Riprova rendering
            </>
          )}
        </Button>
      </div>
    </div>
  );
}
