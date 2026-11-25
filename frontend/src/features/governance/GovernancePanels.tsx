import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Loader2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { Button, Input, Select, Textarea } from "@/components/Controls";
import { Field } from "@/components/Field";
import { StatusBadge } from "@/components/StatusBadge";
import { Modal } from "@/components/Modal";
import { EmptyState, ErrorState, LoadingState } from "@/components/UiState";
import { api } from "@/lib/api";
import { formatDate, todayIso } from "@/lib/dates";
import { cn } from "@/lib/utils";
import { errorMessage } from "@/features/projects/queries";
import { useList } from "@/lib/useList";

import {
  BOARD_LABEL,
  BUCKET_LABEL,
  type BoardItem,
  type Debt,
  type ScheduleData,
  type ScheduleRow,
} from "./types";

function refreshAll(queryClient: ReturnType<typeof useQueryClient>) {
  return Promise.all(
    ["debts", "board", "schedule", "session", "project", "projects"].map((key) =>
      queryClient.invalidateQueries({ queryKey: [key] }),
    ),
  );
}

function DueCell({ due, days }: { due: string | null; days: number | null }) {
  const overdue = days !== null && days < 0;
  return (
    <span className={cn("tabular-nums", overdue && "font-semibold text-danger")}>
      {formatDate(due)}
      {days !== null && (
        <span className="ml-2 text-xs font-normal text-muted-foreground">
          {overdue ? `${-days} gg di ritardo` : days === 0 ? "oggi" : `tra ${days} gg`}
        </span>
      )}
    </span>
  );
}

function ProjectLink({ id, code, name }: { id: string; code: string; name: string }) {
  return (
    <Link to={`/progetti/${id}`} className="hover:underline" title={name}>
      <span className="font-mono">{code}</span>
    </Link>
  );
}

// ── Scadenzario ────────────────────────────────────────────────────────────

export function SchedulePanel({ projectId }: { projectId?: string }) {
  const schedule = useQuery({
    queryKey: ["schedule", projectId ?? "all"],
    queryFn: () =>
      api.get<ScheduleData>(`/debts/schedule${projectId ? `?project=${projectId}` : ""}`),
  });
  if (schedule.isLoading) return <LoadingState rows={4} />;
  if (schedule.isError || !schedule.data)
    return <ErrorState title="Impossibile caricare lo scadenzario" />;
  const { rows, buckets } = schedule.data;
  if (rows.length === 0)
    return (
      <EmptyState
        title="Nessun rientro in programma"
        detail="Qui compaiono i debiti tecnici aperti e le date di rientro indicate sugli esiti."
      />
    );
  const order: ScheduleRow["bucket"][] = ["SCADUTI", "ENTRO_30_GIORNI", "OLTRE", "SENZA_SCADENZA"];
  return (
    <div className="space-y-6" data-testid="schedule">
      <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4" aria-label="Riepilogo scadenze">
        {order.map((bucket) => (
          <li
            key={bucket}
            className={cn(
              "rounded-xl border bg-card p-4 shadow-subtle",
              bucket === "SCADUTI" && (buckets[bucket] ?? 0) > 0
                ? "border-danger/40"
                : "border-border",
            )}
          >
            <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
              {BUCKET_LABEL[bucket]}
            </p>
            <p
              className={cn(
                "mt-2 text-2xl font-semibold tabular-nums",
                bucket === "SCADUTI" && (buckets[bucket] ?? 0) > 0 && "text-danger",
              )}
            >
              {buckets[bucket] ?? 0}
            </p>
          </li>
        ))}
      </ul>
      {order.map((bucket) => {
        const items = rows.filter((r) => r.bucket === bucket);
        if (items.length === 0) return null;
        return (
          <section key={bucket} aria-label={BUCKET_LABEL[bucket]}>
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-widest text-muted-foreground">
              {BUCKET_LABEL[bucket]}
            </h3>
            <div className="overflow-hidden rounded-xl border border-border bg-card">
              <table className="w-full text-sm">
                <thead className="bg-muted text-left text-xs uppercase tracking-wide text-muted-foreground">
                  <tr>
                    <th scope="col" className="px-3 py-2">
                      Scadenza
                    </th>
                    <th scope="col" className="px-3 py-2">
                      Progetto
                    </th>
                    <th scope="col" className="px-3 py-2">
                      Controllo
                    </th>
                    <th scope="col" className="px-3 py-2">
                      Tipo
                    </th>
                    <th scope="col" className="px-3 py-2">
                      Owner
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {items.map((r) => (
                    <tr key={`${r.kind}-${r.id}`}>
                      <td className="px-3 py-2">
                        <DueCell due={r.due_date} days={r.days_to_due} />
                      </td>
                      <td className="px-3 py-2">
                        <ProjectLink id={r.project} code={r.project_code} name={r.project_name} />
                      </td>
                      <td className="px-3 py-2 font-mono">{r.control_code}</td>
                      <td className="px-3 py-2">
                        {r.kind === "DEBITO"
                          ? `Debito ${r.external_id}`.trim()
                          : "Rientro su esito"}
                      </td>
                      <td className="px-3 py-2">{r.owner_name ?? "–"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        );
      })}
    </div>
  );
}

// ── Debiti ─────────────────────────────────────────────────────────────────

function CloseDebtDialog({ debt, onClose }: { debt: Debt; onClose: () => void }) {
  const queryClient = useQueryClient();
  const [note, setNote] = useState("");
  const close = useMutation({
    mutationFn: () => api.post(`/debts/${debt.id}/close`, { note }),
    onSuccess: async () => {
      await refreshAll(queryClient);
      onClose();
    },
  });
  return (
    <Modal
      open
      onOpenChange={(v) => !v && onClose()}
      title={`Chiudi il debito ${debt.external_id || debt.control_code}`}
      description="Il debito risulta rientrato: resta nello storico ma esce dallo scadenzario."
    >
      <Field label="Nota di chiusura" description="Facoltativa.">
        <Textarea
          rows={3}
          className="w-full"
          value={note}
          onChange={(e) => setNote(e.target.value)}
        />
      </Field>
      {close.isError && (
        <p role="alert" className="mt-3 text-sm text-danger">
          {errorMessage(close.error)}
        </p>
      )}
      <div className="mt-5 flex justify-end gap-3">
        <Button type="button" variant="secondary" onClick={onClose}>
          Annulla
        </Button>
        <Button
          type="button"
          variant="primary"
          disabled={close.isPending}
          onClick={() => close.mutate()}
        >
          {close.isPending && <Loader2 className="size-4 animate-spin" aria-hidden />} Chiudi debito
        </Button>
      </div>
    </Modal>
  );
}

export function DebtsPanel({ projectId, canManage }: { projectId?: string; canManage: boolean }) {
  const [status, setStatus] = useState("APERTO");
  const [closing, setClosing] = useState<Debt | null>(null);
  const debts = useList<Debt>(
    "debts",
    `/debts?${projectId ? `project=${projectId}&` : ""}status=${status}`,
  );
  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3">
        <label className="flex items-center gap-2 text-sm">
          Stato
          <Select
            value={status}
            onChange={(e) => setStatus(e.target.value)}
            aria-label="Stato dei debiti"
          >
            <option value="APERTO">Aperti</option>
            <option value="CHIUSO">Chiusi</option>
          </Select>
        </label>
        <span className="ml-auto text-sm text-muted-foreground">
          {debts.data?.length ?? 0} debiti
        </span>
      </div>
      {debts.isLoading && <LoadingState rows={3} />}
      {debts.isError && <ErrorState title="Impossibile caricare i debiti" />}
      {debts.data && debts.data.length === 0 && <EmptyState title="Nessun debito tecnico" />}
      {debts.data && debts.data.length > 0 && (
        <div className="overflow-hidden rounded-xl border border-border bg-card">
          <table className="w-full text-sm" data-testid="debts-table">
            <thead className="bg-muted text-left text-xs uppercase tracking-wide text-muted-foreground">
              <tr>
                <th scope="col" className="px-3 py-2">
                  Debito
                </th>
                {!projectId && (
                  <th scope="col" className="px-3 py-2">
                    Progetto
                  </th>
                )}
                <th scope="col" className="px-3 py-2">
                  Controllo
                </th>
                <th scope="col" className="px-3 py-2">
                  Owner
                </th>
                <th scope="col" className="px-3 py-2">
                  Scadenza
                </th>
                <th scope="col" className="px-3 py-2">
                  Stato
                </th>
                <th scope="col" className="px-3 py-2">
                  <span className="sr-only">Azioni</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {debts.data.map((d) => (
                <tr key={d.id} data-testid={`debt-${d.external_id || d.control_code}`}>
                  <td className="px-3 py-2">
                    <span className="font-mono">{d.external_id || "–"}</span>
                    {d.description && (
                      <span
                        className="block max-w-xs truncate text-xs text-muted-foreground"
                        title={d.description}
                      >
                        {d.description}
                      </span>
                    )}
                  </td>
                  {!projectId && (
                    <td className="px-3 py-2">
                      <ProjectLink id={d.project} code={d.project_code} name={d.project_name} />
                    </td>
                  )}
                  <td className="px-3 py-2 font-mono">{d.control_code}</td>
                  <td className="px-3 py-2">{d.owner_name ?? "–"}</td>
                  <td className="px-3 py-2">
                    {d.status === "APERTO" ? (
                      <DueCell due={d.due_date} days={d.days_to_due} />
                    ) : (
                      formatDate(d.closed_at?.slice(0, 10))
                    )}
                  </td>
                  <td className="px-3 py-2">
                    <StatusBadge status={d.status} />
                  </td>
                  <td className="px-3 py-2 text-right">
                    {canManage && d.status === "APERTO" && (
                      <Button
                        type="button"
                        variant="secondary"
                        onClick={() => setClosing(d)}
                        aria-label={`Chiudi il debito ${d.external_id || d.control_code}`}
                      >
                        <CheckCircle2 className="size-4" aria-hidden /> Chiudi
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {closing && <CloseDebtDialog debt={closing} onClose={() => setClosing(null)} />}
    </div>
  );
}

// ── Board ──────────────────────────────────────────────────────────────────

function DecideDialog({ item, onClose }: { item: BoardItem; onClose: () => void }) {
  const queryClient = useQueryClient();
  const modifying = item.status !== "IN_ATTESA";
  const [status, setStatus] = useState<"APPROVATA_DEROGA" | "RESPINTA">(
    item.status === "RESPINTA" ? "RESPINTA" : "APPROVATA_DEROGA",
  );
  const [date, setDate] = useState(item.decision_date ?? todayIso());
  const [reference, setReference] = useState(item.reference);
  const [notes, setNotes] = useState(item.notes);
  const [reason, setReason] = useState("");
  const [touched, setTouched] = useState(false);
  const reasonError =
    modifying && reason.trim().length < 5
      ? "Indica il motivo della modifica (almeno 5 caratteri)."
      : undefined;
  const refError =
    status === "APPROVATA_DEROGA" && !reference.trim()
      ? "Indica il riferimento (verbale/delibera)."
      : undefined;
  const decide = useMutation({
    mutationFn: () =>
      api.patch(`/board/${item.id}`, {
        status,
        decision_date: date,
        reference,
        notes,
        reason,
        expected_version: item.version,
      }),
    onSuccess: async () => {
      await refreshAll(queryClient);
      onClose();
    },
  });
  return (
    <Modal
      open
      onOpenChange={(v) => !v && onClose()}
      title={`${modifying ? "Modifica decisione" : "Decisione"} Board · ${item.project_code} ${item.control_code}`}
      description={
        modifying
          ? "Solo il Lead può modificare una decisione già presa: serve un motivo e la variazione resta in audit con i valori precedenti."
          : "La decisione del Board la registra il Lead."
      }
    >
      <form
        className="space-y-4"
        noValidate
        onSubmit={(e) => {
          e.preventDefault();
          setTouched(true);
          if (!refError && !reasonError) decide.mutate();
        }}
      >
        <Field label="Esito">
          <Select
            className="w-full"
            value={status}
            onChange={(e) => setStatus(e.target.value as typeof status)}
          >
            <option value="APPROVATA_DEROGA">Deroga approvata</option>
            <option value="RESPINTA">Respinta</option>
          </Select>
        </Field>
        <Field label="Data della decisione" required>
          <Input
            type="date"
            className="w-full"
            max={todayIso()}
            value={date}
            onChange={(e) => setDate(e.target.value)}
          />
        </Field>
        <Field
          label="Riferimento (verbale/delibera)"
          required={status === "APPROVATA_DEROGA"}
          error={touched ? refError : undefined}
        >
          <Input
            className="w-full"
            value={reference}
            onChange={(e) => setReference(e.target.value)}
          />
        </Field>
        <Field label="Note">
          <Textarea
            rows={3}
            className="w-full"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
          />
        </Field>
        {modifying && (
          <Field label="Motivo della modifica" required error={touched ? reasonError : undefined}>
            <Textarea
              rows={2}
              className="w-full"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
          </Field>
        )}
        {decide.isError && (
          <p role="alert" className="text-sm text-danger">
            {errorMessage(decide.error)}
          </p>
        )}
        <div className="flex justify-end gap-3">
          <Button type="button" variant="secondary" onClick={onClose}>
            Annulla
          </Button>
          <Button type="submit" variant="primary" disabled={decide.isPending}>
            {decide.isPending && <Loader2 className="size-4 animate-spin" aria-hidden />} Registra
            decisione
          </Button>
        </div>
      </form>
    </Modal>
  );
}

export function BoardPanel({ projectId, canDecide }: { projectId?: string; canDecide: boolean }) {
  const [deciding, setDeciding] = useState<BoardItem | null>(null);
  const items = useList<BoardItem>("board", `/board${projectId ? `?project=${projectId}` : ""}`);
  return (
    <div className="space-y-4">
      {items.isLoading && <LoadingState rows={3} />}
      {items.isError && <ErrorState title="Impossibile caricare le decisioni Board" />}
      {items.data && items.data.length === 0 && (
        <EmptyState
          title="Nessuna escalation al Board"
          detail="Si apre dalla sessione, sul controllo BLOCCANTE non conforme; la decisione la registra il Lead."
        />
      )}
      {items.data && items.data.length > 0 && (
        <div className="overflow-hidden rounded-xl border border-border bg-card">
          <table className="w-full text-sm" data-testid="board-table">
            <thead className="bg-muted text-left text-xs uppercase tracking-wide text-muted-foreground">
              <tr>
                {!projectId && (
                  <th scope="col" className="px-3 py-2">
                    Progetto
                  </th>
                )}
                <th scope="col" className="px-3 py-2">
                  Controllo
                </th>
                <th scope="col" className="px-3 py-2">
                  Stato
                </th>
                <th scope="col" className="px-3 py-2">
                  Decisione
                </th>
                <th scope="col" className="px-3 py-2">
                  Riferimento
                </th>
                <th scope="col" className="px-3 py-2">
                  <span className="sr-only">Azioni</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {items.data.map((b) => (
                <tr key={b.id} data-testid={`board-${b.control_code}`}>
                  {!projectId && (
                    <td className="px-3 py-2">
                      <ProjectLink id={b.project} code={b.project_code} name={b.project_name} />
                    </td>
                  )}
                  <td className="px-3 py-2 font-mono">{b.control_code}</td>
                  <td className="px-3 py-2">
                    <StatusBadge status={b.status} />
                    <span className="sr-only">{BOARD_LABEL[b.status]}</span>
                  </td>
                  <td className="px-3 py-2">
                    {formatDate(b.decision_date)}
                    {b.decided_by_name && (
                      <span className="block text-xs text-muted-foreground">
                        {b.decided_by_name}
                      </span>
                    )}
                  </td>
                  <td className="px-3 py-2">{b.reference || "–"}</td>
                  <td className="px-3 py-2 text-right">
                    {canDecide && (
                      <Button
                        type="button"
                        variant="secondary"
                        onClick={() => setDeciding(b)}
                        aria-label={`${b.status === "IN_ATTESA" ? "Registra" : "Modifica"} la decisione per ${b.control_code}`}
                      >
                        {b.status === "IN_ATTESA" ? "Registra decisione" : "Modifica decisione"}
                      </Button>
                    )}{" "}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {deciding && <DecideDialog item={deciding} onClose={() => setDeciding(null)} />}
    </div>
  );
}
