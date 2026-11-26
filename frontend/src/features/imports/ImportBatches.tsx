import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Loader2, Undo2 } from "lucide-react";
import { useState } from "react";

import { Button, Input } from "@/components/Controls";
import { Modal } from "@/components/Modal";
import { StatusBadge } from "@/components/StatusBadge";
import { EmptyState, ErrorState, LoadingState } from "@/components/UiState";
import { errorMessage } from "@/features/projects/queries";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/dates";
import { useList } from "@/lib/useList";

export interface Batch {
  id: string;
  source_filename: string;
  status: string;
  as_of: string;
  applied_at: string | null;
  report: { projects?: number; anomalies_total?: number; counters?: Record<string, number> };
  can_rollback: boolean;
  rollback_blockers: string[];
  rolled_back_reason: string;
  rolled_back_by_name: string | null;
}

/** Storico degli import con rollback. */
export function ImportBatches() {
  const queryClient = useQueryClient();
  const batches = useList<Batch>("batches", "/imports/batches");
  const [target, setTarget] = useState<Batch | null>(null);
  const [reason, setReason] = useState("");
  const rollback = useMutation({
    mutationFn: (b: Batch) => api.post(`/imports/batches/${b.id}/rollback`, { reason }),
    onSuccess: async () => {
      setTarget(null);
      setReason("");
      await Promise.all(
        ["batches", "anomalies", "projects", "project"].map((key) =>
          queryClient.invalidateQueries({ queryKey: [key] }),
        ),
      );
    },
  });
  return (
    <section
      className="space-y-3 rounded-xl border border-border bg-card p-6"
      aria-label="Storico import"
    >
      <h2 className="text-xs font-semibold uppercase tracking-widest text-muted-foreground">
        Storico import
      </h2>
      {batches.isLoading && <LoadingState rows={2} />}
      {batches.isError && <ErrorState title="Impossibile caricare gli import" />}
      {batches.data && batches.data.length === 0 && <EmptyState title="Nessun import eseguito" />}
      {batches.data && batches.data.length > 0 && (
        <div
          className="overflow-auto rounded-lg border border-border"
          role="region"
          aria-label="Storico degli import"
          tabIndex={0}
        >
          <table className="w-full min-w-[46rem] text-sm" data-testid="batches-table">
            <thead className="bg-muted text-left text-xs uppercase tracking-wide text-muted-foreground">
              <tr>
                <th scope="col" className="px-3 py-2">
                  File
                </th>
                <th scope="col" className="px-3 py-2">
                  Riferimento
                </th>
                <th scope="col" className="px-3 py-2">
                  Stato
                </th>
                <th scope="col" className="px-3 py-2 text-right">
                  Progetti
                </th>
                <th scope="col" className="px-3 py-2 text-right">
                  Anomalie
                </th>
                <th scope="col" className="px-3 py-2">
                  <span className="sr-only">Azioni</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {batches.data.map((b) => (
                <tr key={b.id} data-testid={`batch-${b.status}`}>
                  <td className="max-w-[18rem] truncate px-3 py-2" title={b.source_filename}>
                    {b.source_filename}
                  </td>
                  <td className="px-3 py-2">{formatDate(b.as_of)}</td>
                  <td className="px-3 py-2">
                    <StatusBadge status={b.status} />
                    {b.status === "ROLLED_BACK" && (
                      <span
                        className="mt-1 block max-w-xs truncate text-xs text-muted-foreground"
                        title={b.rolled_back_reason}
                      >
                        {b.rolled_back_reason}
                      </span>
                    )}
                  </td>
                  <td className="px-3 py-2 text-right tabular-nums">{b.report.projects ?? 0}</td>
                  <td className="px-3 py-2 text-right tabular-nums">
                    {b.report.anomalies_total ?? 0}
                  </td>
                  <td className="px-3 py-2 text-right">
                    {b.status === "APPLIED" && (
                      <Button
                        type="button"
                        variant="danger"
                        disabled={!b.can_rollback}
                        title={b.can_rollback ? undefined : b.rollback_blockers.join(" ")}
                        onClick={() => setTarget(b)}
                      >
                        <Undo2 className="size-4" aria-hidden /> Annulla import
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {target && (
        <Modal
          open
          onOpenChange={(v) => !v && !rollback.isPending && setTarget(null)}
          title={`Annulla l'import di ${target.source_filename}`}
          description="Elimina i progetti creati da questo import e ripristina quelli che ha aggiornato. Resta traccia in audit."
        >
          <label className="block space-y-1 text-sm">
            <span className="font-medium">Motivo</span>
            <Input
              className="w-full"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Almeno 5 caratteri"
            />
          </label>
          {rollback.isError && (
            <p
              role="alert"
              className="mt-3 rounded-lg border border-danger/30 bg-danger-subtle p-3 text-sm text-danger"
            >
              {errorMessage(rollback.error)}
            </p>
          )}
          <div className="mt-5 flex justify-end gap-3">
            <Button
              type="button"
              variant="secondary"
              disabled={rollback.isPending}
              onClick={() => setTarget(null)}
            >
              Indietro
            </Button>
            <Button
              type="button"
              variant="danger"
              disabled={reason.trim().length < 5 || rollback.isPending}
              onClick={() => rollback.mutate(target)}
            >
              {rollback.isPending && <Loader2 className="size-4 animate-spin" aria-hidden />}{" "}
              Annulla import
            </Button>
          </div>
        </Modal>
      )}
    </section>
  );
}
