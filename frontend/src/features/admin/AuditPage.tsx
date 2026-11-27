import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronRight } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { Button, Input, Select } from "@/components/Controls";
import { FilterBar, PageHeader } from "@/components/PageHeader";
import { EmptyState, ErrorState, LoadingState } from "@/components/UiState";
import { api } from "@/lib/api";
import { addDaysIso, todayIso } from "@/lib/dates";

export interface AuditEvent {
  id: number;
  created_at: string;
  actor_id: number | null;
  actor_username: string;
  actor_name: string;
  action: string;
  target_type: string;
  target_id: string;
  target_label: string;
  details: Record<string, unknown>;
}

interface AuditPageResponse {
  next: string | null;
  previous: string | null;
  results: AuditEvent[];
}

interface AdminUserOption {
  id: number;
  username: string;
  first_name: string;
  last_name: string;
}

export interface AuditFilters {
  user: string;
  from: string;
  to: string;
  action: string;
  q: string;
}

const NO_FILTERS: AuditFilters = {
  user: "",
  from: "",
  to: "",
  action: "",
  q: "",
};

const ACTION_CATEGORIES = [
  { value: "", label: "Tutte le aree" },
  { value: "auth.", label: "Accessi (login / logout)" },
  { value: "project.", label: "Progetti" },
  { value: "session.", label: "Sessioni" },
  { value: "sessions.", label: "Pianificazione sessioni" },
  { value: "debt.", label: "Debiti tecnici" },
  { value: "board.", label: "Decisioni Board" },
  { value: "closure.", label: "Chiusura progetti" },
  { value: "report.", label: "Report PDF" },
  { value: "export.", label: "Export Excel" },
  { value: "catalog.", label: "Catalogo controlli" },
  { value: "registry.", label: "Anagrafiche" },
  { value: "import.", label: "Import Excel" },
  { value: "user.", label: "Utenti" },
  { value: "role.", label: "Ruoli e permessi" },
  { value: "kpi.", label: "Parametri KPI" },
  { value: "backup.", label: "Database e backup" },
] as const;

const ACTION_LABELS: Record<string, string> = {
  "auth.login": "Accesso effettuato",
  "auth.logout": "Uscita effettuata",
  "project.created": "Progetto censito",
  "project.updated": "Progetto modificato",
  "project.archived": "Progetto archiviato",
  "project.unarchived": "Progetto riattivato",
  "project.deleted": "Progetto eliminato",
  "project.reopened": "Progetto riaperto",
  "project.closed": "Progetto chiuso",
  "session.created": "Sessione creata",
  "session.saved": "Sessione salvata",
  "session.executed": "Sessione eseguita",
  "session.cancelled": "Sessione annullata",
  "sessions.plan_batch": "Pianificazione verifiche",
  "debt.created": "Debito creato",
  "debt.updated": "Debito modificato",
  "debt.closed": "Debito chiuso",
  "debt.deleted": "Debito eliminato",
  "board.requested": "Escalation Board richiesta",
  "board.decision_changed": "Decisione Board registrata",
  "closure.requested": "Chiusura richiesta",
  "closure.approved": "Chiusura approvata",
  "closure.rejected": "Chiusura respinta",
  "report.generated": "Snapshot report creato",
  "report.rendered": "Report PDF generato",
  "report.rendered_again": "Report PDF rigenerato",
  "report.downloaded": "Report PDF scaricato",
  "report.failed": "Errore rendering PDF",
  "report.integrity_failed": "Integrità report fallita",
  "export.run": "Export Excel eseguito",
  "evidence.downloaded": "Evidenza scaricata",
  "catalog.draft_created": "Bozza catalogo creata",
  "catalog.draft_deleted": "Bozza catalogo eliminata",
  "catalog.published": "Catalogo pubblicato",
  "catalog.retired": "Catalogo ritirato",
  "catalog.definition_added": "Controllo aggiunto",
  "catalog.definition_updated": "Controllo modificato",
  "catalog.definition_removed": "Controllo rimosso",
  "registry.created": "Anagrafica creata",
  "registry.updated": "Anagrafica modificata",
  "registry.deleted": "Anagrafica eliminata",
  "registry.deactivated": "Anagrafica disattivata",
  "import.applied": "Import Excel applicato",
  "import.rolled_back": "Rollback import Excel",
  "import.anomaly_decided": "Anomalia import decisa",
  "user.created": "Utente creato",
  "user.updated": "Utente modificato",
  "user.deleted": "Utente eliminato",
  "user.password_set": "Password reimpostata",
  "role.capabilities_updated": "Permessi ruolo aggiornati",
  "kpi.settings_changed": "Parametri KPI modificati",
  "backup.created": "Backup applicativo creato",
  "backup.verified": "Integrità backup verificata",
  "backup.failed": "Backup fallito",
};

const dateTimeFmt = new Intl.DateTimeFormat("it-IT", {
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
});

function formatDateTime(iso: string): string {
  return dateTimeFmt.format(new Date(iso));
}

function summarizeDetails(details: Record<string, unknown>): string {
  const entries = Object.entries(details).filter(
    ([, v]) => v !== null && v !== undefined && v !== "",
  );
  if (entries.length === 0) return "—";
  return entries
    .slice(0, 4)
    .map(([k, v]) => {
      const text = typeof v === "object" ? JSON.stringify(v) : String(v);
      return `${k}: ${text.length > 48 ? `${text.slice(0, 45)}…` : text}`;
    })
    .join(" · ");
}

function DetailsCell({ details }: { details: Record<string, unknown> }) {
  const [expanded, setExpanded] = useState(false);
  const entries = Object.entries(details).filter(
    ([, v]) => v !== null && v !== undefined && v !== "",
  );
  if (entries.length === 0) return <>—</>;
  const hasMore = entries.length > 4 || entries.some(([, v]) => String(v).length > 48);
  return (
    <div className="space-y-1">
      {expanded ? (
        <pre className="max-h-44 overflow-auto rounded border border-border bg-muted/40 p-2 font-mono text-[11px] text-foreground">
          {JSON.stringify(details, null, 2)}
        </pre>
      ) : (
        <span>{summarizeDetails(details)}</span>
      )}
      {hasMore && (
        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          className="inline-flex items-center gap-0.5 text-[11px] font-medium text-accent hover:underline"
        >
          {expanded ? (
            <>
              <ChevronDown className="size-3" aria-hidden /> Riduci dettagli
            </>
          ) : (
            <>
              <ChevronRight className="size-3" aria-hidden /> Espandi dettagli ({entries.length})
            </>
          )}
        </button>
      )}
    </div>
  );
}

function auditQueryString(filters: AuditFilters): string {
  const params = new URLSearchParams();
  if (filters.user) params.set("user", filters.user);
  if (filters.from) params.set("from", filters.from);
  if (filters.to) params.set("to", filters.to);
  if (filters.action) params.set("action", filters.action);
  if (filters.q.trim()) params.set("q", filters.q.trim());
  return params.toString();
}

function cursorOf(next: string | null): string | undefined {
  if (!next) return undefined;
  return new URL(next, window.location.origin).searchParams.get("cursor") ?? undefined;
}

/** Registro di audit delle operazioni utente, visibile solo all'amministratore. */
export function AuditPage() {
  const [filters, setFilters] = useState<AuditFilters>(NO_FILTERS);
  const qs = auditQueryString(filters);
  const invalidRange = Boolean(filters.from && filters.to && filters.from > filters.to);

  const usersQuery = useQuery({
    queryKey: ["admin", "users", "options"],
    queryFn: () => api.get<{ results: AdminUserOption[] }>("/admin/users"),
  });

  const auditQuery = useInfiniteQuery({
    queryKey: ["admin", "audit", qs],
    initialPageParam: "",
    enabled: !invalidRange,
    queryFn: ({ pageParam }) => {
      const params = new URLSearchParams(qs);
      if (pageParam) params.set("cursor", pageParam);
      const suffix = params.toString();
      return api.get<AuditPageResponse>(`/admin/audit${suffix ? `?${suffix}` : ""}`);
    },
    getNextPageParam: (last) => cursorOf(last.next),
  });

  const rows = auditQuery.data?.pages.flatMap((p) => p.results) ?? [];
  const users = usersQuery.data?.results ?? [];
  const set = <K extends keyof AuditFilters>(key: K, value: AuditFilters[K]) =>
    setFilters((current) => ({ ...current, [key]: value }));
  const applyPreset = (daysBack: number) => {
    const today = todayIso();
    setFilters((current) => ({
      ...current,
      from: daysBack === 0 ? today : addDaysIso(today, -daysBack),
      to: today,
    }));
  };
  const active = JSON.stringify(filters) !== JSON.stringify(NO_FILTERS);

  return (
    <section className="space-y-6">
      <PageHeader
        eyebrow="Amministrazione"
        title="Audit"
        description="Registro cronologico delle operazioni eseguite dagli utenti nell'applicazione, filtrabile per utente e periodo."
      />

      <FilterBar label="Filtri registro audit">
        <label className="space-y-1 text-xs font-medium text-muted-foreground">
          Utente
          <Select
            value={filters.user}
            onChange={(event) => set("user", event.target.value)}
            className="block min-w-[12rem] text-foreground"
          >
            <option value="">Tutti gli utenti</option>
            {users.map((u) => {
              const fullName = `${u.first_name} ${u.last_name}`.trim();
              return (
                <option key={u.id} value={String(u.id)}>
                  {fullName ? `${fullName} (${u.username})` : u.username}
                </option>
              );
            })}
          </Select>
        </label>

        <label className="space-y-1 text-xs font-medium text-muted-foreground">
          Dal
          <Input
            type="date"
            value={filters.from}
            onChange={(event) => set("from", event.target.value)}
            className="block text-foreground"
          />
        </label>

        <label className="space-y-1 text-xs font-medium text-muted-foreground">
          Al
          <Input
            type="date"
            value={filters.to}
            onChange={(event) => set("to", event.target.value)}
            className="block text-foreground"
          />
        </label>

        <div className="flex items-center gap-1 pt-4" role="group" aria-label="Preset periodo">
          {[
            { label: "Oggi", days: 0 },
            { label: "7 gg", days: 7 },
            { label: "30 gg", days: 30 },
          ].map((preset) => (
            <Button
              key={preset.label}
              type="button"
              variant="secondary"
              className="h-9 px-2.5 text-xs"
              onClick={() => applyPreset(preset.days)}
            >
              {preset.label}
            </Button>
          ))}
        </div>

        <label className="space-y-1 text-xs font-medium text-muted-foreground">
          Area
          <Select
            value={filters.action}
            onChange={(event) => set("action", event.target.value)}
            className="block text-foreground"
          >
            {ACTION_CATEGORIES.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </Select>
        </label>

        <label className="space-y-1 text-xs font-medium text-muted-foreground">
          Cerca
          <Input
            type="search"
            placeholder="Oggetto o azione…"
            value={filters.q}
            onChange={(event) => set("q", event.target.value)}
            className="block w-48 text-foreground"
          />
        </label>

        {active && (
          <Button type="button" variant="secondary" onClick={() => setFilters(NO_FILTERS)}>
            Azzera filtri
          </Button>
        )}
      </FilterBar>

      {invalidRange && (
        <p
          role="alert"
          className="rounded-lg border border-danger/30 bg-danger-subtle p-3 text-sm text-danger"
        >
          La data iniziale («Dal») non può essere successiva alla data finale («Al»).
        </p>
      )}

      {!invalidRange && auditQuery.isLoading && <LoadingState rows={6} />}

      {!invalidRange && auditQuery.isError && (
        <ErrorState
          title="Impossibile caricare il registro di audit"
          action={
            <Button type="button" variant="secondary" onClick={() => void auditQuery.refetch()}>
              Riprova
            </Button>
          }
        />
      )}

      {!invalidRange && auditQuery.data && rows.length === 0 && (
        <EmptyState
          title={active ? "Nessuna operazione con questi filtri" : "Nessuna operazione registrata"}
          detail="Le operazioni eseguite dagli utenti compariranno qui in ordine cronologico inverso."
        />
      )}

      {!invalidRange && rows.length > 0 && (
        <div className="overflow-x-auto rounded-xl border border-border bg-card shadow-subtle">
          <table className="w-full min-w-[56rem] text-left text-sm" data-testid="audit-table">
            <caption className="sr-only">Registro di audit delle operazioni utente</caption>
            <thead className="border-b border-border text-xs uppercase tracking-wide text-muted-foreground">
              <tr>
                {["Data e ora", "Utente", "Operazione", "Oggetto", "Dettagli"].map((h) => (
                  <th key={h} scope="col" className="px-3.5 py-2.5 font-medium">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border align-top">
              {rows.map((ev) => (
                <tr key={ev.id} data-testid="audit-row">
                  <td className="whitespace-nowrap px-3.5 py-2.5 font-mono text-xs text-muted-foreground">
                    {formatDateTime(ev.created_at)}
                  </td>
                  <td className="px-3.5 py-2.5">
                    <p className="font-medium text-foreground">
                      {ev.actor_name || ev.actor_username || "Sistema"}
                    </p>
                    {ev.actor_username && ev.actor_name && ev.actor_name !== ev.actor_username && (
                      <p className="font-mono text-xs text-muted-foreground">{ev.actor_username}</p>
                    )}
                  </td>
                  <td className="px-3.5 py-2.5">
                    <p className="font-medium text-foreground">
                      {ACTION_LABELS[ev.action] ?? ev.action}
                    </p>
                    <p className="font-mono text-[11px] text-muted-foreground">{ev.action}</p>
                  </td>
                  <td className="max-w-[16rem] px-3.5 py-2.5">
                    {ev.target_type === "Project" &&
                    ev.target_id &&
                    ev.action !== "project.deleted" ? (
                      <Link
                        to={`/progetti/${ev.target_id}`}
                        className="break-words font-medium text-accent hover:underline"
                      >
                        {ev.target_label || ev.target_id}
                      </Link>
                    ) : (
                      <p className="break-words text-foreground">{ev.target_label || "—"}</p>
                    )}
                    {ev.target_type && (
                      <p className="text-xs text-muted-foreground">{ev.target_type}</p>
                    )}
                  </td>
                  <td className="max-w-[22rem] break-words px-3.5 py-2.5 text-xs text-muted-foreground">
                    <DetailsCell details={ev.details} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {!invalidRange && auditQuery.hasNextPage && (
        <div className="flex justify-center">
          <Button
            type="button"
            variant="secondary"
            disabled={auditQuery.isFetchingNextPage}
            onClick={() => void auditQuery.fetchNextPage()}
          >
            {auditQuery.isFetchingNextPage ? "Caricamento…" : "Carica altri eventi"}
          </Button>
        </div>
      )}
    </section>
  );
}
