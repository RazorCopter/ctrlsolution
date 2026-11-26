import { useMutation } from "@tanstack/react-query";
import { Archive, ArchiveRestore, Loader2, Trash2 } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { Button, Input } from "@/components/Controls";
import { Modal } from "@/components/Modal";
import { api } from "@/lib/api";

import { errorMessage, useRefreshProject } from "./queries";
import type { ProjectDetail } from "./types";

/** M5 B2.2: eliminazione definitiva o archiviazione reversibile, riservate all'Admin applicativo
 * (`projects.delete`, verificata anche lato API: questi pulsanti compaiono solo se il backend ha
 * già dichiarato `can_delete`/il ruolo ha la capability — la visibilità qui è solo comodità,
 * l'enforcement reale è server-side). */
export function ProjectAdminActions({ project }: { project: ProjectDetail }) {
  const navigate = useNavigate();
  const refresh = useRefreshProject();
  const [mode, setMode] = useState<"delete" | "archive" | "unarchive" | null>(null);
  const [reason, setReason] = useState("");

  const deleteMutation = useMutation({
    mutationFn: () =>
      api.delete(`/projects/${project.id}`, {
        body: { reason, expected_version: project.version },
      }),
    onSuccess: () => navigate("/progetti"),
  });
  const archiveMutation = useMutation({
    mutationFn: () => api.post(`/projects/${project.id}/archive`, { reason }),
    onSuccess: async () => {
      setMode(null);
      setReason("");
      await refresh();
    },
  });
  const unarchiveMutation = useMutation({
    mutationFn: () => api.post(`/projects/${project.id}/unarchive`),
    onSuccess: async () => {
      setMode(null);
      await refresh();
    },
  });

  const close = () => {
    setMode(null);
    setReason("");
  };

  return (
    <div className="flex items-center gap-2">
      {project.archived ? (
        <Button variant="secondary" onClick={() => setMode("unarchive")}>
          <ArchiveRestore className="size-4" aria-hidden /> Riattiva dall'archivio
        </Button>
      ) : (
        <>
          <Button
            variant="secondary"
            onClick={() => setMode("archive")}
            title="Esce dalle viste operative e dai KPI correnti; i PDF già emessi non cambiano."
          >
            <Archive className="size-4" aria-hidden /> Archivia
          </Button>
          <Button
            variant="danger"
            onClick={() => setMode("delete")}
            disabled={!project.can_delete}
            title={
              project.can_delete
                ? "Eliminazione definitiva: nessuno storico da conservare."
                : `Non eliminabile: ${project.delete_blockers.join("; ")}. Usa Archivia.`
            }
          >
            <Trash2 className="size-4" aria-hidden /> Elimina
          </Button>
        </>
      )}

      {mode === "delete" && (
        <Modal
          open
          onOpenChange={(v) => !v && !deleteMutation.isPending && close()}
          title={`Elimina definitivamente ${project.code}`}
          description={`${project.code} · ${project.name} — questa azione non è reversibile: il progetto, le sue sessioni e i suoi controlli vengono rimossi definitivamente. Nessuna sessione eseguita, evidenza, debito, Board o report è associata a questo progetto.`}
        >
          <label className="block space-y-1 text-sm">
            <span className="font-medium">Motivo dell'eliminazione</span>
            <Input
              className="w-full"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Almeno 5 caratteri (es. «censito per errore, duplicato di SOL-2026-003»)"
            />
          </label>
          {deleteMutation.isError && (
            <p role="alert" className="mt-3 text-sm text-danger">
              {errorMessage(deleteMutation.error)}
            </p>
          )}
          <div className="mt-5 flex justify-end gap-3">
            <Button variant="secondary" disabled={deleteMutation.isPending} onClick={close}>
              Annulla
            </Button>
            <Button
              variant="danger"
              disabled={reason.trim().length < 5 || deleteMutation.isPending}
              onClick={() => deleteMutation.mutate()}
            >
              {deleteMutation.isPending && <Loader2 className="size-4 animate-spin" aria-hidden />}{" "}
              Elimina definitivamente
            </Button>
          </div>
        </Modal>
      )}

      {mode === "archive" && (
        <Modal
          open
          onOpenChange={(v) => !v && !archiveMutation.isPending && close()}
          title={`Archivia ${project.code}`}
          description="Il progetto esce dalle viste operative e dai KPI correnti, ma resta raggiungibile e reversibile: nessun PDF già emesso cambia. Il re-import da Excel non lo riattiverà."
        >
          <label className="block space-y-1 text-sm">
            <span className="font-medium">Motivo dell'archiviazione</span>
            <Input
              className="w-full"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Almeno 5 caratteri"
            />
          </label>
          {archiveMutation.isError && (
            <p role="alert" className="mt-3 text-sm text-danger">
              {errorMessage(archiveMutation.error)}
            </p>
          )}
          <div className="mt-5 flex justify-end gap-3">
            <Button variant="secondary" disabled={archiveMutation.isPending} onClick={close}>
              Annulla
            </Button>
            <Button
              variant="primary"
              disabled={reason.trim().length < 5 || archiveMutation.isPending}
              onClick={() => archiveMutation.mutate()}
            >
              {archiveMutation.isPending && <Loader2 className="size-4 animate-spin" aria-hidden />}{" "}
              Archivia
            </Button>
          </div>
        </Modal>
      )}

      {mode === "unarchive" && (
        <Modal
          open
          onOpenChange={(v) => !v && !unarchiveMutation.isPending && close()}
          title={`Riattiva ${project.code}`}
          description="Il progetto torna nelle viste operative e nei KPI correnti."
        >
          {unarchiveMutation.isError && (
            <p role="alert" className="mb-3 text-sm text-danger">
              {errorMessage(unarchiveMutation.error)}
            </p>
          )}
          <div className="flex justify-end gap-3">
            <Button variant="secondary" disabled={unarchiveMutation.isPending} onClick={close}>
              Annulla
            </Button>
            <Button
              variant="primary"
              disabled={unarchiveMutation.isPending}
              onClick={() => unarchiveMutation.mutate()}
            >
              {unarchiveMutation.isPending && (
                <Loader2 className="size-4 animate-spin" aria-hidden />
              )}{" "}
              Riattiva
            </Button>
          </div>
        </Modal>
      )}
    </div>
  );
}
