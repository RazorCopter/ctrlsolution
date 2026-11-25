import { useMutation, useQuery } from "@tanstack/react-query";
import { CheckCircle2, CircleX, Loader2, Lock, TriangleAlert } from "lucide-react";
import { useState } from "react";

import { Button, Input, Select, Textarea } from "@/components/Controls";
import { Field } from "@/components/Field";
import { StatusBadge } from "@/components/StatusBadge";
import { ErrorState, LoadingState } from "@/components/UiState";
import { api } from "@/lib/api";
import { addDaysIso, formatDate, todayIso } from "@/lib/dates";
import { cn } from "@/lib/utils";

import { errorMessage, usePersons, useRefreshProject } from "./queries";
import type { ClosureOutcome, ClosureState, ProjectDetail } from "./types";
import { SectionCard } from "./ui";

const OUTCOME_HELP: Record<ClosureOutcome, string> = {
  CERTIFICATO: "Tutti i controlli applicabili sono Conformi e non restano debiti aperti.",
  CHIUSO_CON_DEBITI:
    "Nessun bloccante non conforme: i non bloccanti non conformi hanno un debito tecnico con owner e scadenza.",
  CHIUSO_CON_DEROGA: "Ci sono bloccanti non conformi, tutti con una deroga approvata dal Board.",
};

/** Tab «Chiusura» (Discovery §5.5-E): checklist R5, esito proposto, richiesta e approvazione del Lead. */
export function ClosureTab({ project }: { project: ProjectDetail }) {
  const refresh = useRefreshProject();
  const persons = usePersons();
  const state = useQuery({
    queryKey: ["project", project.id, "closure", project.version, project.status],
    queryFn: () => api.get<ClosureState>(`/projects/${project.id}/closure`),
  });
  const [notes, setNotes] = useState("");
  const [docOwner, setDocOwner] = useState("");
  const [docDue, setDocDue] = useState(addDaysIso(todayIso(), 60));
  const [decisionNotes, setDecisionNotes] = useState("");
  const [rejectReason, setRejectReason] = useState("");
  const [rejecting, setRejecting] = useState(false);

  const act = useMutation({
    mutationFn: ({ path, body }: { path: string; body: unknown }) =>
      api.post(`/projects/${project.id}/closure/${path}`, body),
    onSuccess: async () => {
      setRejecting(false);
      await refresh();
      await state.refetch();
    },
  });

  if (state.isLoading) return <LoadingState rows={4} />;
  if (state.isError || !state.data) return <ErrorState title="Impossibile caricare la chiusura" />;
  const { checklist, closure, can_request: canRequest, can_decide: canDecide } = state.data;
  const closed = project.status === "CHIUSO";
  const proposed = checklist?.proposed_outcome ?? null;

  return (
    <div className="space-y-6" data-testid="closure-tab">
      {closed && closure && (
        <div
          role="status"
          data-testid="closure-result"
          className="flex flex-wrap items-center gap-3 rounded-xl border border-ok/30 bg-ok-subtle p-4 text-ok"
        >
          <Lock className="size-5" aria-hidden />
          <p className="text-sm">
            <strong>Progetto chiuso il {formatDate(closure.approved_at?.slice(0, 10))}</strong> —
            sola lettura.
          </p>
          <StatusBadge status={closure.outcome} />
          {closure.decision_notes && (
            <span className="basis-full text-sm text-foreground">
              Approvazione: {closure.decision_notes}
            </span>
          )}
        </div>
      )}
      {project.status === "IN_CHIUSURA" && closure && (
        <div
          role="status"
          data-testid="closure-pending"
          className="rounded-xl border border-warn/30 bg-warn-subtle p-4 text-sm text-warn"
        >
          <strong>Chiusura richiesta</strong> da {closure.requested_by ?? "n.d."} il{" "}
          {formatDate(closure.requested_at?.slice(0, 10))}: in attesa dell&apos;approvazione del
          Lead. <StatusBadge status={closure.outcome} />
          {closure.notes && (
            <span className="mt-1 block text-foreground">Note: {closure.notes}</span>
          )}
        </div>
      )}
      {closure?.status === "RESPINTA" && project.status === "ATTIVO" && (
        <div
          role="status"
          className="rounded-xl border border-danger/30 bg-danger-subtle p-4 text-sm text-danger"
        >
          <strong>Ultima richiesta respinta.</strong> {closure.decision_notes}
        </div>
      )}

      {checklist && (
        <SectionCard
          title="Checklist di chiusura (R5)"
          action={
            proposed && (
              <span className="flex items-center gap-2 text-xs text-muted-foreground">
                Esito {closed ? "" : "proposto"}: <StatusBadge status={proposed} />
              </span>
            )
          }
        >
          {proposed && (
            <p className="mb-4 text-sm text-muted-foreground">{OUTCOME_HELP[proposed]}</p>
          )}
          <ul className="divide-y divide-border" aria-label="Voci della checklist">
            {checklist.items.map((item) => (
              <li
                key={item.key}
                className="flex items-start gap-3 py-3"
                data-testid={`check-${item.key}`}
                data-ok={item.ok}
              >
                {item.ok ? (
                  <CheckCircle2
                    className="mt-0.5 size-5 shrink-0 text-ok"
                    aria-label="Soddisfatta"
                  />
                ) : (
                  <CircleX
                    className="mt-0.5 size-5 shrink-0 text-danger"
                    aria-label="Non soddisfatta"
                  />
                )}
                <div className="min-w-0">
                  <p className={cn("text-sm font-medium", !item.ok && "text-danger")}>
                    {item.label}
                  </p>
                  {item.detail && <p className="text-sm text-muted-foreground">{item.detail}</p>}
                </div>
              </li>
            ))}
          </ul>
          {checklist.warnings.map((w) => (
            <p key={w} className="mt-3 flex items-start gap-2 text-sm text-warn">
              <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden /> {w}
            </p>
          ))}
        </SectionCard>
      )}

      {project.status === "ATTIVO" &&
        checklist &&
        checklist.proposed_debts.length > 0 &&
        canRequest && (
          <SectionCard title="Debiti proposti per la documentazione">
            <p className="mb-3 text-sm text-muted-foreground">
              {checklist.proposed_debts.map((d) => d.control).join(", ")} incompleti a fine
              progetto: viene proposto un debito tecnico automatico. Indica owner e scadenza e verrà
              registrato con la richiesta.
            </p>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Owner del debito" required>
                <Select
                  className="w-full"
                  value={docOwner}
                  onChange={(e) => setDocOwner(e.target.value)}
                >
                  <option value="">Seleziona…</option>
                  {(persons.data ?? []).map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.full_name}
                    </option>
                  ))}
                </Select>
              </Field>
              <Field label="Scadenza del debito" required>
                <Input
                  type="date"
                  className="w-full"
                  min={todayIso()}
                  value={docDue}
                  onChange={(e) => setDocDue(e.target.value)}
                />
              </Field>
            </div>
          </SectionCard>
        )}

      {project.status === "ATTIVO" && canRequest && (
        <SectionCard title="Richiesta di chiusura">
          <Field label="Note per il Lead" description="Facoltative.">
            <Textarea
              rows={3}
              className="w-full"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
          </Field>
          {act.isError && (
            <p role="alert" className="mt-3 rounded-lg bg-danger-subtle p-3 text-sm text-danger">
              {errorMessage(act.error)}
            </p>
          )}
          <div className="mt-4 flex items-center gap-3">
            <Button
              type="button"
              variant="primary"
              disabled={
                act.isPending ||
                (!checklist?.can_close && !(checklist?.proposed_debts.length && docOwner))
              }
              onClick={() =>
                act.mutate({
                  path: "request",
                  body: {
                    notes,
                    ...(checklist?.proposed_debts.length && docOwner
                      ? { doc_owner: docOwner, doc_due_date: docDue }
                      : {}),
                  },
                })
              }
            >
              {act.isPending && <Loader2 className="size-4 animate-spin" aria-hidden />}
              Richiedi chiusura
            </Button>
            {!checklist?.can_close && (
              <span className="text-sm text-muted-foreground">
                {checklist?.proposed_debts.length
                  ? "Indica owner e scadenza dei debiti proposti."
                  : "Risolvi le voci non soddisfatte della checklist."}
              </span>
            )}
          </div>
        </SectionCard>
      )}

      {project.status === "IN_CHIUSURA" && canDecide && (
        <SectionCard title="Decisione del Lead">
          <Field label="Note di approvazione" description="Facoltative.">
            <Textarea
              rows={2}
              className="w-full"
              value={decisionNotes}
              onChange={(e) => setDecisionNotes(e.target.value)}
            />
          </Field>
          {rejecting && (
            <div className="mt-4">
              <Field label="Motivo del rifiuto" required>
                <Textarea
                  rows={2}
                  className="w-full"
                  value={rejectReason}
                  onChange={(e) => setRejectReason(e.target.value)}
                />
              </Field>
            </div>
          )}
          {act.isError && (
            <p role="alert" className="mt-3 rounded-lg bg-danger-subtle p-3 text-sm text-danger">
              {errorMessage(act.error)}
            </p>
          )}
          <div className="mt-4 flex flex-wrap gap-3">
            <Button
              type="button"
              variant="primary"
              disabled={act.isPending}
              onClick={() => act.mutate({ path: "approve", body: { notes: decisionNotes } })}
            >
              {act.isPending && <Loader2 className="size-4 animate-spin" aria-hidden />}
              Approva chiusura
            </Button>
            {rejecting ? (
              <Button
                type="button"
                variant="danger"
                disabled={act.isPending || rejectReason.trim().length < 5}
                onClick={() => act.mutate({ path: "reject", body: { reason: rejectReason } })}
              >
                Conferma rifiuto
              </Button>
            ) : (
              <Button type="button" variant="secondary" onClick={() => setRejecting(true)}>
                Respingi
              </Button>
            )}
          </div>
        </SectionCard>
      )}

      {!closed && !canRequest && !canDecide && project.status === "ATTIVO" && (
        <p className="text-sm text-muted-foreground">
          Solo l&apos;owner del progetto o un Lead può richiedere la chiusura.
        </p>
      )}
    </div>
  );
}
