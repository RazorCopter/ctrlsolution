import { useMutation } from "@tanstack/react-query";
import { Gavel, Landmark, Loader2 } from "lucide-react";
import { useState } from "react";

import { Button, Input, Select } from "@/components/Controls";
import { StatusBadge } from "@/components/StatusBadge";
import { api } from "@/lib/api";
import { formatDate, todayIso } from "@/lib/dates";

import { errorMessage } from "./queries";
import type { Assessment, PersonRef } from "./types";

/**
 * R4 sul singolo esito non conforme: BLOCCANTE → escalation al Board; NON BLOCCANTE → debito
 * tecnico (owner + scadenza) oppure data di rientro. Si registra a bozza di sessione aperta.
 */
export function RowGovernance({
  assessment: a,
  dueDate,
  editable,
  persons,
  onChanged,
}: {
  assessment: Assessment;
  /** Data di rientro attuale (bozza inclusa). */
  dueDate: string | null;
  editable: boolean;
  persons: PersonRef[];
  onChanged: () => void;
}) {
  const blocking = a.priority === "BLOCCANTE";
  const [formOpen, setFormOpen] = useState(false);
  const [externalId, setExternalId] = useState("");
  const [owner, setOwner] = useState("");
  const [due, setDue] = useState("");
  const [description, setDescription] = useState("");

  const escalate = useMutation({
    mutationFn: () => api.post("/board", { assessment: a.id }),
    onSuccess: onChanged,
  });
  const createDebt = useMutation({
    mutationFn: () =>
      api.post("/debts", {
        assessment: a.id,
        owner,
        due_date: due,
        external_id: externalId.trim(),
        description: description.trim(),
      }),
    onSuccess: () => {
      setFormOpen(false);
      onChanged();
    },
  });

  const debtOk = a.debt?.status === "APERTO" && a.debt.owner_name && a.debt.due_date;
  const covered = blocking ? Boolean(a.board) : Boolean(debtOk || dueDate);

  return (
    <div
      className="space-y-3 rounded-lg border border-border bg-sunken p-3"
      role="group"
      aria-label={`Governance di ${a.code}`}
      data-testid={`governance-${a.code}`}
    >
      <p className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
        {blocking ? (
          <Landmark className="size-3.5" aria-hidden />
        ) : (
          <Gavel className="size-3.5" aria-hidden />
        )}
        {blocking ? "Escalation Board (R4)" : "Debito tecnico o rientro (R4)"}
        {!covered && (
          <span className="ml-1 rounded-full border border-danger/30 bg-danger-subtle px-2 py-0.5 text-2xs font-medium normal-case tracking-normal text-danger">
            Mancante
          </span>
        )}
      </p>

      {blocking ? (
        a.board ? (
          <p className="flex flex-wrap items-center gap-2 text-sm">
            <StatusBadge status={a.board.status} />
            {a.board.reference && (
              <span className="text-muted-foreground">{a.board.reference}</span>
            )}
            {a.board.decision_date && (
              <span className="text-muted-foreground">{formatDate(a.board.decision_date)}</span>
            )}
          </p>
        ) : editable ? (
          <div className="space-y-2">
            <p className="text-sm text-muted-foreground">
              Un controllo bloccante non conforme richiede una decisione del Board (almeno «In
              attesa»).
            </p>
            <Button
              type="button"
              variant="secondary"
              disabled={escalate.isPending}
              onClick={() => escalate.mutate()}
            >
              {escalate.isPending && <Loader2 className="size-4 animate-spin" aria-hidden />}
              Escalation Board
            </Button>
            {escalate.isError && (
              <p role="alert" className="text-sm text-danger">
                {errorMessage(escalate.error)}
              </p>
            )}
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">Nessuna escalation registrata.</p>
        )
      ) : (
        <div className="space-y-2">
          {a.debt ? (
            <p className="flex flex-wrap items-center gap-2 text-sm">
              <StatusBadge status={a.debt.status} />
              <span className="font-mono">{a.debt.external_id || "senza id"}</span>
              <span className="break-words text-muted-foreground">
                {a.debt.owner_name ?? "owner n.d."} · scadenza {formatDate(a.debt.due_date)}
              </span>
            </p>
          ) : dueDate ? (
            <p className="text-sm text-muted-foreground">
              Rientro previsto il {formatDate(dueDate)} (nessun debito registrato).
            </p>
          ) : (
            <p className="text-sm text-muted-foreground">
              Registra un debito con owner e scadenza, oppure indica la data di rientro sopra.
            </p>
          )}
          {editable && !a.debt && !formOpen && (
            <Button type="button" variant="secondary" onClick={() => setFormOpen(true)}>
              Registra debito
            </Button>
          )}
          {editable && formOpen && (
            <div className="grid gap-3 rounded-lg border border-accent/30 bg-accent-subtle/40 p-3 sm:grid-cols-2">
              <label className="space-y-1 text-sm">
                <span className="font-medium">Debito # (facoltativo)</span>
                <Input
                  className="w-full"
                  value={externalId}
                  onChange={(e) => setExternalId(e.target.value)}
                  placeholder="#306234"
                />
              </label>
              <label className="space-y-1 text-sm">
                <span className="font-medium">Owner del debito</span>
                <Select className="w-full" value={owner} onChange={(e) => setOwner(e.target.value)}>
                  <option value="">Seleziona…</option>
                  {persons.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.full_name}
                    </option>
                  ))}
                </Select>
              </label>
              <label className="space-y-1 text-sm">
                <span className="font-medium">Scadenza del rientro</span>
                <Input
                  type="date"
                  className="w-full"
                  min={todayIso()}
                  value={due}
                  onChange={(e) => setDue(e.target.value)}
                />
              </label>
              <label className="space-y-1 text-sm">
                <span className="font-medium">Descrizione</span>
                <Input
                  className="w-full"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                />
              </label>
              {createDebt.isError && (
                <p role="alert" className="text-sm text-danger sm:col-span-2">
                  {errorMessage(createDebt.error)}
                </p>
              )}
              <div className="flex gap-2 sm:col-span-2">
                <Button
                  type="button"
                  variant="primary"
                  disabled={!owner || !due || createDebt.isPending}
                  onClick={() => createDebt.mutate()}
                >
                  {createDebt.isPending && <Loader2 className="size-4 animate-spin" aria-hidden />}
                  Salva debito
                </Button>
                <Button type="button" variant="secondary" onClick={() => setFormOpen(false)}>
                  Annulla
                </Button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
