import * as Dialog from "@radix-ui/react-dialog";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, ArrowLeft, CheckCheck, Loader2, Save } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";

import { Button, Input, Select, Textarea } from "@/components/Controls";
import { ConfirmActionDialog } from "@/components/ConfirmActionDialog";
import { Field } from "@/components/Field";
import { StatusBadge } from "@/components/StatusBadge";
import { useToast } from "@/components/Toast";
import { EmptyState, ErrorState, LoadingState } from "@/components/UiState";
import { api } from "@/lib/api";
import { addDaysIso, formatDate, todayIso } from "@/lib/dates";
import { formatPercent } from "@/lib/format";
import { SCOPE_LABEL, countByOutcome, isChanged, liveIaa } from "@/lib/sessions";
import { cn } from "@/lib/utils";

import { AssessmentRow, type Draft } from "./AssessmentRow";
import { HelpDot } from "@/components/Hint";
import { errorMessage, usePersons, useRefreshProject, useSessionDetail } from "./queries";
import { r4Missing } from "./r4";
import type { SessionDetail } from "./types";

type Drafts = Record<string, Draft>;

export function SessionPage() {
  const { projectId, sessionId } = useParams();
  const [search] = useSearchParams();
  const focus = search.get("focus");
  const navigate = useNavigate();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const refresh = useRefreshProject();
  const session = useSessionDetail(sessionId);
  const persons = usePersons();

  const [drafts, setDrafts] = useState<Drafts>({});
  const [scope, setScope] = useState("");
  const [onlyChanged, setOnlyChanged] = useState(false);
  const [onlyNonConforming, setOnlyNonConforming] = useState(false);
  const [onlyOpen, setOnlyOpen] = useState(false);
  const [text, setText] = useState("");
  const [noteErrors, setNoteErrors] = useState<Set<string>>(new Set());
  const [dialogOpen, setDialogOpen] = useState(false);
  const [leaveOpen, setLeaveOpen] = useState(false);

  const dirty = Object.keys(drafts).length > 0;
  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  const onChange = useCallback((id: string, patch: Draft) => {
    setDrafts((current) => ({ ...current, [id]: { ...current[id], ...patch } }));
    setNoteErrors((current) => {
      if (!current.has(id)) return current;
      const next = new Set(current);
      next.delete(id);
      return next;
    });
  }, []);

  const data = session.data;
  const editable = Boolean(data && data.status === "PIANIFICATA" && data.can_execute);

  /** Valori effettivi (server + bozza) di ogni riga. */
  const merged = useMemo(
    () =>
      (data?.assessments ?? []).map((a) => {
        const d = drafts[a.id];
        return {
          a,
          outcome: d?.outcome ?? a.outcome,
          note: d?.note ?? a.note,
          due: d && "due_date" in d ? d.due_date : a.due_date,
        };
      }),
    [data, drafts],
  );

  const stats = useMemo(() => {
    const outcomes = merged.map((m) => m.outcome);
    const counts = countByOutcome(outcomes);
    return {
      iaa: liveIaa(outcomes),
      counts,
      blocking: merged.filter(
        (m) =>
          m.a.priority === "BLOCCANTE" &&
          m.outcome !== "CONFORME" &&
          m.outcome !== "NON_APPLICABILE",
      ).length,
      r4: merged.filter((m) => r4Missing(m.a, m.outcome, m.due)).length,
      changed: merged.filter((m) => isChanged(m.a.previous_outcome, m.outcome)).length,
    };
  }, [merged]);

  const visible = useMemo(() => {
    const needle = text.trim().toLocaleLowerCase("it");
    return merged.filter(({ a, outcome }) => {
      if (scope && a.scope !== scope) return false;
      if (onlyChanged && !isChanged(a.previous_outcome, outcome)) return false;
      if (onlyNonConforming && outcome !== "NON_CONFORME") return false;
      if (onlyOpen && outcome !== "NON_CONFORME" && outcome !== "DA_REVISIONARE") return false;
      if (needle && !`${a.code} ${a.title}`.toLocaleLowerCase("it").includes(needle)) return false;
      return true;
    });
  }, [merged, scope, onlyChanged, onlyNonConforming, onlyOpen, text]);

  /** Righe NA senza motivo: R7, controllato prima di chiamare il server. */
  function reasonMissing(): Set<string> {
    return new Set(
      merged.filter((m) => m.outcome === "NON_APPLICABILE" && !m.note.trim()).map((m) => m.a.id),
    );
  }

  const save = useMutation({
    mutationFn: () => {
      const items = Object.entries(drafts).map(([id, patch]) => ({
        id,
        expected_version: data?.assessments.find((a) => a.id === id)?.version,
        ...patch,
      }));
      return api.post<SessionDetail>(`/sessions/${sessionId}/save`, { items });
    },
    onSuccess: async (updated) => {
      queryClient.setQueryData(["session", sessionId], updated);
      setDrafts({});
      await refresh();
      toast({ tone: "ok", title: "Bozza salvata" });
    },
  });

  async function saveDraft(): Promise<boolean> {
    const missing = reasonMissing();
    setNoteErrors(missing);
    if (missing.size > 0) return false;
    if (!dirty) return true;
    try {
      await save.mutateAsync();
      return true;
    } catch {
      return false;
    }
  }

  const evidenceChanged = useCallback(() => {
    void queryClient.invalidateQueries({ queryKey: ["session", sessionId] });
  }, [queryClient, sessionId]);

  if (session.isLoading) return <LoadingState rows={8} />;
  if (session.isError || !data) return <ErrorState title="Impossibile caricare la sessione" />;
  const pid = projectId ?? data.project.id;
  const date = data.executed_date ?? data.planned_date;

  return (
    <section className="space-y-6 pb-4">
      <Link
        to={`/progetti/${pid}?tab=sessioni`}
        onClick={(event) => {
          if (dirty) {
            event.preventDefault();
            setLeaveOpen(true);
          }
        }}
        className="ease-out-soft inline-flex max-w-full items-center gap-1.5 text-sm text-muted-foreground transition-colors duration-fast hover:text-foreground"
      >
        <ArrowLeft className="size-4 shrink-0" aria-hidden />
        <span className="truncate">
          {data.project.code} · {data.project.name}
        </span>
      </Link>

      <header className="rounded-2xl border border-border bg-card p-6 shadow-subtle">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-accent">
              Esecuzione sessione
            </p>
            <h1 className="mt-1 flex flex-wrap items-center gap-3 text-2xl font-semibold tracking-tight">
              Sessione #{data.seq}
              <StatusBadge status={data.status} />
            </h1>
            <p className="mt-2 text-sm text-muted-foreground">
              {data.status === "PIANIFICATA" && `Pianificata per il ${formatDate(date)}`}
              {data.status === "ESEGUITA" &&
                `Eseguita il ${formatDate(data.executed_date)}${data.next_verification_date ? ` · prossima verifica ${formatDate(data.next_verification_date)}` : ""}`}
              {data.status === "ANNULLATA" && "Sessione annullata"}
              {data.architect_name ? ` · ${data.architect_name}` : ""}
              {data.copied_from_seq
                ? ` · esiti copiati dalla sessione #${data.copied_from_seq}`
                : ""}
            </p>
          </div>
          {data.status === "ESEGUITA" && (
            <div className="text-right">
              <p className="text-xs text-muted-foreground">IAA della sessione</p>
              <p className="text-2xl font-semibold tabular-nums">
                {data.iaa ? formatPercent(data.iaa, 2) : "–"}
              </p>
            </div>
          )}
        </div>
        {data.summary && data.status !== "PIANIFICATA" && (
          <p className="mt-4 border-t border-border pt-3 text-sm text-muted-foreground">
            {data.summary}
          </p>
        )}
      </header>

      <div
        role="group"
        aria-label="Filtri controlli"
        className="flex flex-wrap items-center gap-x-4 gap-y-3 rounded-xl border border-border bg-card p-3"
      >
        <label className="flex items-center gap-2 text-sm">
          Ambito
          <Select value={scope} onChange={(e) => setScope(e.target.value)}>
            <option value="">Tutti</option>
            {Object.entries(SCOPE_LABEL).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            className="size-4 accent-accent"
            checked={onlyChanged}
            onChange={(e) => setOnlyChanged(e.target.checked)}
          />
          Solo cambiati
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            className="size-4 accent-accent"
            checked={onlyNonConforming}
            onChange={(e) => setOnlyNonConforming(e.target.checked)}
          />
          Solo non conformi
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            className="size-4 accent-accent"
            checked={onlyOpen}
            onChange={(e) => setOnlyOpen(e.target.checked)}
          />
          Solo aperti (NC + DR)
        </label>
        <Input
          type="search"
          aria-label="Cerca un controllo"
          placeholder="Cerca codice o titolo…"
          className="w-full sm:w-56"
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
        <span className="ml-auto text-sm text-muted-foreground" aria-live="polite">
          {visible.length} di {merged.length} controlli
        </span>
      </div>

      {save.isError && (
        <p role="alert" className="rounded-lg bg-danger-subtle p-3 text-sm text-danger">
          {errorMessage(save.error)}
        </p>
      )}

      {visible.length === 0 ? (
        <EmptyState title="Nessun controllo con questi filtri" />
      ) : (
        <ul className="space-y-3" aria-label="Controlli della sessione">
          {visible.map(({ a }) => (
            <AssessmentRow
              key={a.id}
              assessment={a}
              draft={drafts[a.id]}
              editable={editable}
              canAttach={data.can_attach}
              removal={data.evidence_removal}
              persons={persons.data ?? []}
              focused={focus === a.code}
              noteError={noteErrors.has(a.id)}
              onChange={onChange}
              onEvidenceChanged={evidenceChanged}
              onGovernanceChanged={evidenceChanged}
            />
          ))}
        </ul>
      )}

      <div
        data-testid="session-bar"
        className="sticky bottom-0 z-20 -mx-4 border-t border-border bg-card/95 px-4 py-3 shadow-raised backdrop-blur md:-mx-7 md:px-7"
      >
        <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-4">
          <dl className="flex min-w-0 flex-wrap items-center gap-x-8 gap-y-2">
            <div>
              <dt className="flex items-center gap-1 text-2xs font-medium uppercase tracking-wide text-muted-foreground">
                {editable ? "IAA live" : "IAA"}
                <HelpDot label="IAA live" side="top" className="size-4">
                  Anteprima: Conformi / (controlli − Non applicabili) sugli esiti che vedi ora,
                  bozza inclusa. Il valore ufficiale è quello del backend, dopo il salvataggio.
                </HelpDot>
              </dt>
              <dd className="text-xl font-semibold tabular-nums" data-testid="live-iaa">
                {stats.iaa === null ? "–" : formatPercent(stats.iaa, 1)}
              </dd>
            </div>
            <div>
              <dt className="text-2xs font-medium uppercase tracking-wide text-muted-foreground">
                Bloccanti aperti
              </dt>
              <dd
                className={cn(
                  "ease-out-soft text-xl font-semibold tabular-nums transition-colors duration-fast",
                  stats.blocking > 0 && "text-danger",
                )}
                data-testid="blocking-open"
              >
                {stats.blocking}
              </dd>
            </div>
            <div>
              <dt className="text-2xs font-medium uppercase tracking-wide text-muted-foreground">
                Governance R4 mancante
              </dt>
              <dd
                className={cn(
                  "ease-out-soft text-xl font-semibold tabular-nums transition-colors duration-fast",
                  stats.r4 > 0 && "text-danger",
                )}
                data-testid="r4-missing"
              >
                {stats.r4}
              </dd>
            </div>
            <div>
              <dt className="text-2xs font-medium uppercase tracking-wide text-muted-foreground">
                Cambiati
              </dt>
              <dd className="text-xl font-semibold tabular-nums" data-testid="changed-count">
                {stats.changed}
              </dd>
            </div>
            <div>
              <dt className="text-2xs font-medium uppercase tracking-wide text-muted-foreground">
                Da revisionare
              </dt>
              <dd className="text-xl font-semibold tabular-nums">{stats.counts.DA_REVISIONARE}</dd>
            </div>
          </dl>
          {editable ? (
            <div className="flex flex-wrap items-center gap-3">
              {dirty && (
                <span className="text-xs text-muted-foreground" data-testid="unsaved">
                  {Object.keys(drafts).length} modifiche non salvate
                </span>
              )}
              <Button
                type="button"
                variant="secondary"
                disabled={!dirty || save.isPending}
                onClick={() => void saveDraft()}
              >
                {save.isPending ? (
                  <Loader2 className="size-4 animate-spin" aria-hidden />
                ) : (
                  <Save className="size-4" aria-hidden />
                )}
                Salva bozza
              </Button>
              <Button
                type="button"
                variant="primary"
                onClick={() => void saveDraft().then((ok) => ok && setDialogOpen(true))}
              >
                <CheckCheck className="size-4" aria-hidden /> Conferma sessione
              </Button>
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">
              {data.status === "PIANIFICATA"
                ? "Non hai i permessi per eseguire questa sessione."
                : "Sessione storicizzata: sola lettura."}
            </p>
          )}
        </div>
      </div>

      {editable && (
        <ExecuteDialog
          open={dialogOpen}
          onOpenChange={setDialogOpen}
          session={data}
          projectActive={data.project.status === "ATTIVO"}
          pendingReview={stats.counts.DA_REVISIONARE}
        />
      )}

      <ConfirmActionDialog
        open={leaveOpen}
        onOpenChange={setLeaveOpen}
        title="Modifiche non salvate"
        description={`Ci sono ${Object.keys(drafts).length} modifiche in bozza non ancora salvate. Vuoi uscire senza salvare?`}
        pending={false}
        onConfirm={() => {
          setDrafts({});
          setLeaveOpen(false);
          navigate(`/progetti/${pid}?tab=sessioni`);
        }}
      />
    </section>
  );
}

// ── Conferma ───────────────────────────────────────────────────────────────

function ExecuteDialog({
  open,
  onOpenChange,
  session,
  projectActive,
  pendingReview,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  session: SessionDetail;
  projectActive: boolean;
  pendingReview: number;
}) {
  const navigate = useNavigate();
  const refresh = useRefreshProject();
  const today = todayIso();
  const [executed, setExecuted] = useState(today);
  const [nextDate, setNextDate] = useState("");
  const [summary, setSummary] = useState(session.summary);
  const [touched, setTouched] = useState(false);

  const nextError = !projectActive
    ? undefined
    : !nextDate
      ? "La prossima verifica è obbligatoria (R3)."
      : nextDate <= executed || nextDate < today
        ? "Deve essere successiva alla sessione e non nel passato."
        : undefined;
  const executedError = !executed
    ? "Indica la data di esecuzione."
    : executed > today
      ? "Una sessione futura non può essere eseguita (R1)."
      : undefined;

  const run = useMutation({
    mutationFn: () =>
      api.post<{
        session: SessionDetail;
        next_session: { seq: number; planned_date: string } | null;
      }>(`/sessions/${session.id}/execute`, {
        executed_date: executed,
        next_verification_date: nextDate || null,
        summary,
      }),
    onSuccess: async (result) => {
      await refresh();
      navigate(`/progetti/${session.project.id}?tab=sessioni`, {
        state: {
          executed: {
            seq: session.seq,
            nextDate: result.next_session?.planned_date ?? null,
          },
        },
      });
    },
  });

  return (
    <Dialog.Root open={open} onOpenChange={(value) => !run.isPending && onOpenChange(value)}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 animate-fade-in bg-black/50" />
        <Dialog.Content className="fixed left-1/2 top-1/2 z-50 max-h-[90dvh] w-[min(34rem,calc(100vw-2rem))] -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-xl border border-border bg-card p-6 shadow-raised">
          <Dialog.Title className="text-lg font-semibold">
            Conferma la sessione #{session.seq}
          </Dialog.Title>
          <Dialog.Description className="mt-1 text-sm text-muted-foreground">
            Una volta eseguita la sessione diventa uno storico non modificabile e ne viene
            pianificata una nuova con gli stessi esiti.
          </Dialog.Description>
          {pendingReview > 0 && (
            <p className="mt-4 flex items-start gap-2 rounded-lg border border-warn/30 bg-warn-subtle p-3 text-sm text-warn">
              <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden />
              {pendingReview} controlli sono ancora «Da revisionare»: contano come non conformi
              nell&apos;IAA.
            </p>
          )}
          <form
            className="mt-5 space-y-4"
            noValidate
            onSubmit={(event) => {
              event.preventDefault();
              setTouched(true);
              if (!executedError && !nextError) run.mutate();
            }}
          >
            <Field label="Data di esecuzione" required error={touched ? executedError : undefined}>
              <Input
                type="date"
                className="w-full"
                max={today}
                value={executed}
                onChange={(e) => setExecuted(e.target.value)}
              />
            </Field>
            <Field
              label="Prossima verifica"
              required={projectActive}
              error={touched ? nextError : undefined}
              help="Regola R3: un progetto attivo ha sempre una prossima verifica. Sarà pianificata subito, con gli esiti di questa sessione già copiati."
            >
              <Input
                type="date"
                className="w-full"
                min={addDaysIso(executed || today, 1)}
                value={nextDate}
                onChange={(e) => setNextDate(e.target.value)}
              />
            </Field>
            <div className="flex flex-wrap gap-2 text-xs text-muted-foreground">
              Suggerimenti:
              {[14, 30, 60].map((days) => (
                <button
                  key={days}
                  type="button"
                  className="ease-out-soft rounded-full border border-border bg-background px-2.5 py-0.5 transition-colors duration-fast hover:bg-muted hover:text-foreground"
                  onClick={() => setNextDate(addDaysIso(executed || today, days))}
                >
                  +{days} giorni
                </button>
              ))}
            </div>
            <Field
              label="Riepilogo della sessione"
              description="Facoltativo: decisioni e punti emersi."
            >
              <Textarea
                className="w-full"
                rows={3}
                value={summary}
                onChange={(e) => setSummary(e.target.value)}
              />
            </Field>
            {run.isError && (
              <p role="alert" className="rounded-lg bg-danger-subtle p-3 text-sm text-danger">
                {errorMessage(run.error)}
              </p>
            )}
            <div className="flex justify-end gap-3 pt-2">
              <Button
                type="button"
                variant="secondary"
                disabled={run.isPending}
                onClick={() => onOpenChange(false)}
              >
                Annulla
              </Button>
              <Button type="submit" variant="primary" disabled={run.isPending}>
                {run.isPending && <Loader2 className="size-4 animate-spin" aria-hidden />}
                Segna come eseguita
              </Button>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
