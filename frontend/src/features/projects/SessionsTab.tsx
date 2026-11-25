import { useMutation } from "@tanstack/react-query";
import { CalendarPlus, GitCommitHorizontal, Loader2, Play } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { Button, Input } from "@/components/Controls";
import { Field } from "@/components/Field";
import { StatusBadge } from "@/components/StatusBadge";
import { EmptyState, ErrorState, LoadingState } from "@/components/UiState";
import { api } from "@/lib/api";
import { addDaysIso, daysFromToday, formatDate, todayIso } from "@/lib/dates";
import { formatPercent } from "@/lib/format";
import { OUTCOMES, type Outcome } from "@/lib/sessions";
import { cn } from "@/lib/utils";

import { errorMessage, useProjectSessions, useRefreshProject } from "./queries";
import type { ProjectDetail, SessionDetail, SessionSummary } from "./types";
import { OutcomeBar, SectionCard } from "./ui";

const COUNT_LABEL: Record<Outcome, string> = {
  CONFORME: "conformi",
  NON_CONFORME: "non conformi",
  DA_REVISIONARE: "da revisionare",
  NON_APPLICABILE: "non applicabili",
};

function PlanSessionForm({ project }: { project: ProjectDetail }) {
  const refresh = useRefreshProject();
  const [date, setDate] = useState(addDaysIso(todayIso(), 14));
  const plan = useMutation({
    mutationFn: () =>
      api.post<SessionDetail>(`/projects/${project.id}/sessions`, { planned_date: date }),
    onSuccess: () => refresh(),
  });
  return (
    <SectionCard title="Pianifica una verifica">
      <form
        className="flex flex-wrap items-end gap-4"
        onSubmit={(event) => {
          event.preventDefault();
          plan.mutate();
        }}
      >
        <Field
          label="Data della verifica"
          help="La nuova sessione parte con gli esiti dell'ultima sessione eseguita (copia-avanti, R2): dovrai solo aggiornare ciò che è cambiato."
          className="w-48"
        >
          <Input
            type="date"
            className="w-full"
            min={todayIso()}
            value={date}
            onChange={(e) => setDate(e.target.value)}
            required
          />
        </Field>
        <Button type="submit" variant="primary" disabled={plan.isPending || !date}>
          {plan.isPending ? (
            <Loader2 className="size-4 animate-spin" aria-hidden />
          ) : (
            <CalendarPlus className="size-4" aria-hidden />
          )}
          Pianifica
        </Button>
      </form>
      {plan.isError && (
        <p role="alert" className="mt-3 rounded-lg bg-danger-subtle p-3 text-sm text-danger">
          {errorMessage(plan.error)}
        </p>
      )}
    </SectionCard>
  );
}

function SessionCard({ session, project }: { session: SessionSummary; project: ProjectDetail }) {
  const planned = session.status === "PIANIFICATA";
  const date = session.executed_date ?? session.planned_date;
  const overdue =
    planned && session.planned_date !== null && daysFromToday(session.planned_date) < 0;
  const href = `/progetti/${project.id}/sessioni/${session.id}`;
  return (
    <li
      data-testid={`session-${session.seq}`}
      data-status={session.status}
      className={cn(
        "relative rounded-xl border bg-card p-5 shadow-subtle",
        planned ? "border-dashed border-muted-foreground/50" : "border-border",
        session.status === "ANNULLATA" && "opacity-60",
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex min-w-0 items-center gap-4">
          <span
            className={cn(
              "flex size-11 shrink-0 items-center justify-center rounded-full border text-sm font-semibold tabular-nums",
              planned
                ? "border-dashed border-muted-foreground/60"
                : "border-accent/40 bg-accent-subtle text-accent",
            )}
          >
            #{session.seq}
          </span>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={session.status} />
              <span className="text-sm font-medium">{formatDate(date)}</span>
              {overdue && (
                <span className="rounded-full border border-danger/30 bg-danger-subtle px-2 py-0.5 text-xs font-medium text-danger">
                  Scaduta
                </span>
              )}
            </div>
            <p className="mt-1 truncate text-xs text-muted-foreground">
              {session.architect_name ?? "Architetto n.d."}
              {session.pm_name ? ` · PM ${session.pm_name}` : ""}
              {session.copied_from_seq ? ` · da sessione #${session.copied_from_seq}` : ""}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-6">
          {session.status !== "ANNULLATA" && (
            <div className="w-56 space-y-1.5">
              <OutcomeBar counts={session.counts} />
              <p className="flex flex-wrap gap-x-3 gap-y-0.5 text-xs text-muted-foreground">
                {OUTCOMES.filter((o) => session.counts[o] > 0).map((o) => (
                  <span key={o}>
                    {session.counts[o]} {COUNT_LABEL[o]}
                  </span>
                ))}
              </p>
            </div>
          )}
          {session.status === "ESEGUITA" && (
            <div className="text-right">
              <p className="text-xs text-muted-foreground">IAA</p>
              <p className="text-lg font-semibold tabular-nums">
                {session.iaa ? formatPercent(session.iaa, 1) : "–"}
              </p>
            </div>
          )}
          {session.changed_count > 0 && (
            <span className="inline-flex items-center gap-1 rounded-full border border-accent/40 bg-accent-subtle px-2 py-0.5 text-xs font-medium text-accent">
              <GitCommitHorizontal className="size-3.5" aria-hidden />
              {session.changed_count} {session.changed_count === 1 ? "cambiato" : "cambiati"}
            </span>
          )}
          {session.status !== "ANNULLATA" && (
            <Link
              to={href}
              className={cn(
                "inline-flex min-h-9 items-center gap-2 rounded-md px-4 py-2 text-sm font-medium transition-colors",
                planned && project.can_execute
                  ? "bg-accent text-accent-foreground hover:bg-accent/85"
                  : "border border-input bg-background hover:bg-muted",
              )}
              aria-label={`${planned && project.can_execute ? "Esegui" : "Apri"} la sessione ${session.seq}`}
            >
              {planned && project.can_execute ? (
                <>
                  <Play className="size-4" aria-hidden /> Esegui
                </>
              ) : (
                "Apri"
              )}
            </Link>
          )}
        </div>
      </div>
      {session.summary && (
        <p className="mt-4 border-t border-border pt-3 text-sm text-muted-foreground">
          {session.summary}
        </p>
      )}
    </li>
  );
}

export function SessionsTab({ project }: { project: ProjectDetail }) {
  const sessions = useProjectSessions(project.id);
  if (sessions.isLoading) return <LoadingState rows={4} />;
  if (sessions.isError || !sessions.data)
    return <ErrorState title="Impossibile caricare le sessioni" />;
  const rows = [...sessions.data].sort((a, b) => b.seq - a.seq);
  const hasPlanned = rows.some((s) => s.status === "PIANIFICATA");
  const canPlan =
    project.can_execute && !hasPlanned && !["CHIUSO", "IN_CHIUSURA"].includes(project.status);
  return (
    <div className="space-y-6">
      {!hasPlanned && project.status === "ATTIVO" && (
        <div
          role="alert"
          className="rounded-xl border border-danger/30 bg-danger-subtle p-4 text-sm text-danger"
        >
          <strong>Nessuna verifica pianificata.</strong> Un progetto attivo deve sempre avere una
          prossima verifica (regola R3){canPlan ? ": pianificala qui sotto." : "."}
        </div>
      )}
      {canPlan && <PlanSessionForm project={project} />}
      {rows.length === 0 ? (
        <EmptyState title="Nessuna sessione" />
      ) : (
        <ol className="space-y-4" aria-label="Sessioni di verifica">
          {rows.map((session) => (
            <SessionCard key={session.id} session={session} project={project} />
          ))}
        </ol>
      )}
    </div>
  );
}
