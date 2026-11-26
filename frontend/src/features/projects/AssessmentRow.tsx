import { useMutation } from "@tanstack/react-query";
import { ChevronRight, FileUp, Link2, Loader2, Paperclip, Trash2 } from "lucide-react";
import { memo, useEffect, useRef, useState } from "react";

import { Button, Input, Select, Textarea } from "@/components/Controls";
import { StatusBadge } from "@/components/StatusBadge";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/dates";
import {
  OUTCOME_META,
  OUTCOMES,
  SCOPE_LABEL,
  TONE_CLASSES,
  isChanged,
  type Outcome,
} from "@/lib/sessions";
import { cn } from "@/lib/utils";

import { errorMessage } from "./queries";
import { r4Missing } from "./r4";
import { RowGovernance } from "./RowGovernance";
import type { Assessment, Evidence, PersonRef } from "./types";
import { ChangedMarker, OutcomeBadge } from "./ui";

export interface Draft {
  outcome?: Outcome;
  note?: string;
  action_owner?: string | null;
  due_date?: string | null;
}

// ── Evidenze: link o file ──────────────────────────────────────────────────

function EvidencePanel({
  assessmentId,
  code,
  evidences,
  canAttach,
  removal,
  onChanged,
}: {
  assessmentId: string;
  code: string;
  evidences: Evidence[];
  canAttach: boolean;
  /** IL-022: "free" = rimozione diretta; "reason" = solo Lead, con motivo (sessione eseguita). */
  removal: "none" | "free" | "reason";
  onChanged: () => void;
}) {
  const [removing, setRemoving] = useState<string | null>(null);
  const [reason, setReason] = useState("");
  const [mode, setMode] = useState<"link" | "file" | null>(null);
  const [title, setTitle] = useState("");
  const [url, setUrl] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  const reset = () => {
    setMode(null);
    setTitle("");
    setUrl("");
    setFile(null);
  };
  const add = useMutation({
    mutationFn: () => {
      if (mode === "file") {
        const body = new FormData();
        body.append("title", title.trim());
        if (file) body.append("file", file);
        return api.post(`/assessments/${assessmentId}/evidences`, body);
      }
      return api.post(`/assessments/${assessmentId}/evidences`, {
        title: title.trim(),
        url: url.trim(),
      });
    },
    onSuccess: () => {
      reset();
      onChanged();
    },
  });
  const remove = useMutation({
    mutationFn: (id: string) =>
      api.delete(
        `/evidences/${id}`,
        removal === "reason" ? { body: { reason: reason.trim() } } : {},
      ),
    onSuccess: () => {
      setRemoving(null);
      setReason("");
      onChanged();
    },
  });

  const valid =
    title.trim() && (mode === "link" ? /^https?:\/\//i.test(url.trim()) : Boolean(file));

  return (
    <div
      className="space-y-3 rounded-lg border border-border bg-sunken p-3"
      role="group"
      aria-label={`Evidenze di ${code}`}
    >
      <p className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
        <Paperclip className="size-3.5" aria-hidden /> Evidenze ({evidences.length})
      </p>
      {evidences.length === 0 && (
        <p className="text-sm text-muted-foreground">Nessuna evidenza allegata.</p>
      )}
      <ul className="space-y-1.5">
        {evidences.map((evidence) => (
          <li
            key={evidence.id}
            className="flex flex-wrap items-center gap-3 rounded-lg border border-border bg-card px-3 py-2 text-sm"
          >
            {evidence.kind === "FILE" ? (
              <FileUp className="size-4 shrink-0 text-muted-foreground" aria-hidden />
            ) : (
              <Link2 className="size-4 shrink-0 text-muted-foreground" aria-hidden />
            )}
            <span className="min-w-0 flex-1">
              {evidence.kind === "FILE" && evidence.download_url ? (
                <a
                  href={evidence.download_url}
                  className="font-medium text-accent hover:underline"
                  download
                >
                  {evidence.title}
                </a>
              ) : (
                <a
                  href={evidence.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="font-medium text-accent hover:underline"
                >
                  {evidence.title}
                </a>
              )}
              <span
                className="block truncate text-xs text-muted-foreground"
                title={evidence.kind === "FILE" ? (evidence.file_name ?? undefined) : evidence.url}
              >
                {evidence.kind === "FILE" ? evidence.file_name : evidence.url}
                {evidence.uploaded_by_name ? ` · ${evidence.uploaded_by_name}` : ""}
              </span>
            </span>
            {removal !== "none" && (
              <button
                type="button"
                aria-label={`Rimuovi l'evidenza ${evidence.title}`}
                disabled={remove.isPending}
                onClick={() =>
                  removal === "reason" ? setRemoving(evidence.id) : remove.mutate(evidence.id)
                }
                className="ease-out-soft rounded p-1 text-muted-foreground transition-colors duration-fast hover:bg-muted hover:text-danger"
              >
                <Trash2 className="size-4" aria-hidden />
              </button>
            )}
            {removing === evidence.id && (
              <div className="basis-full space-y-2 rounded-lg border border-danger/30 bg-danger-subtle/40 p-3">
                <label className="block space-y-1 text-sm">
                  <span className="font-medium">
                    Motivo della rimozione (sessione eseguita: riservata al Lead, finisce in audit)
                  </span>
                  <Input
                    className="w-full"
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                    placeholder="Almeno 5 caratteri"
                  />
                </label>
                {remove.isError && (
                  <p role="alert" className="text-sm text-danger">
                    {errorMessage(remove.error)}
                  </p>
                )}
                <div className="flex gap-2">
                  <Button
                    type="button"
                    variant="danger"
                    disabled={reason.trim().length < 5 || remove.isPending}
                    onClick={() => remove.mutate(evidence.id)}
                  >
                    Rimuovi evidenza
                  </Button>
                  <Button type="button" variant="secondary" onClick={() => setRemoving(null)}>
                    Annulla
                  </Button>
                </div>
              </div>
            )}
          </li>
        ))}
      </ul>

      {canAttach && mode === null && (
        <div className="flex flex-wrap gap-2">
          <Button type="button" variant="secondary" onClick={() => setMode("link")}>
            <Link2 className="size-4" aria-hidden /> Aggiungi link
          </Button>
          <Button type="button" variant="secondary" onClick={() => setMode("file")}>
            <FileUp className="size-4" aria-hidden /> Carica file
          </Button>
        </div>
      )}
      {canAttach && mode !== null && (
        <div className="space-y-3 rounded-lg border border-accent/30 bg-accent-subtle/40 p-3">
          <div className="grid gap-3 md:grid-cols-2">
            <label className="space-y-1 text-sm">
              <span className="font-medium">Titolo</span>
              <Input
                className="w-full"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Es. Verbale incontro ITSO"
              />
            </label>
            {mode === "link" ? (
              <label className="space-y-1 text-sm">
                <span className="font-medium">Indirizzo (http/https)</span>
                <Input
                  className="w-full"
                  type="url"
                  value={url}
                  onChange={(e) => setUrl(e.target.value)}
                  placeholder="https://…"
                />
              </label>
            ) : (
              <label className="space-y-1 text-sm">
                <span className="font-medium">File</span>
                <Input
                  ref={fileInput}
                  className="w-full"
                  type="file"
                  accept=".pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.txt,.csv,.md,.png,.jpg,.jpeg,.msg,.eml,.zip"
                  onChange={(e) => setFile(e.target.files?.[0] ?? null)}
                />
              </label>
            )}
          </div>
          {add.isError && (
            <p role="alert" className="text-sm text-danger">
              {errorMessage(add.error)}
            </p>
          )}
          <div className="flex gap-2">
            <Button
              type="button"
              variant="primary"
              disabled={!valid || add.isPending}
              onClick={() => add.mutate()}
            >
              {add.isPending && <Loader2 className="size-4 animate-spin" aria-hidden />}
              {mode === "link" ? "Salva link" : "Carica"}
            </Button>
            <Button type="button" variant="secondary" onClick={reset} disabled={add.isPending}>
              Annulla
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}

// ── Riga di controllo ──────────────────────────────────────────────────────

interface RowProps {
  assessment: Assessment;
  draft?: Draft;
  editable: boolean;
  canAttach: boolean;
  removal: "none" | "free" | "reason";
  persons: PersonRef[];
  focused: boolean;
  noteError: boolean;
  onGovernanceChanged: () => void;
  onChange: (id: string, patch: Draft) => void;
  onEvidenceChanged: () => void;
}

function AssessmentRowBase({
  assessment: a,
  draft,
  editable,
  canAttach,
  removal,
  persons,
  focused,
  noteError,
  onGovernanceChanged,
  onChange,
  onEvidenceChanged,
}: RowProps) {
  const outcome = draft?.outcome ?? a.outcome;
  const note = draft?.note ?? a.note;
  const owner = draft && "action_owner" in draft ? draft.action_owner : a.action_owner;
  const due = draft && "due_date" in draft ? draft.due_date : a.due_date;
  const changed = isChanged(a.previous_outcome, outcome);
  const [open, setOpen] = useState(focused);
  const [fullText, setFullText] = useState(false);
  const ref = useRef<HTMLLIElement>(null);

  useEffect(() => {
    if (focused) ref.current?.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [focused]);
  const gap = r4Missing(a, outcome, due);
  const detailsOpen = open || noteError;
  // un esito che richiede governance (R4) apre i dettagli, che poi restano aperti
  useEffect(() => {
    if (gap && editable) setOpen(true);
  }, [gap, editable]);
  const needsReason = outcome === "NON_APPLICABILE";
  const missingEvidence = a.evidence_required && a.evidences.length === 0;

  return (
    <li
      ref={ref}
      data-testid={`row-${a.code}`}
      data-outcome={outcome}
      className={cn(
        "ease-out-soft rounded-xl border bg-card p-4 transition-colors duration-base",
        focused ? "border-accent ring-1 ring-accent/40" : "border-border",
        draft && "border-l-4 border-l-accent",
      )}
    >
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0 flex-1 basis-80">
          <div className="flex flex-wrap items-center gap-2">
            <span className="break-all font-mono text-xs font-semibold tabular-nums text-muted-foreground">
              {a.code}
            </span>
            <StatusBadge status={a.priority} />
            <span className="text-xs text-muted-foreground">{SCOPE_LABEL[a.scope] ?? a.scope}</span>
            {changed && <ChangedMarker previous={a.previous_outcome} />}
            {gap && (
              <span className="rounded-full border border-danger/30 bg-danger-subtle px-2 py-0.5 text-xs font-medium text-danger">
                {a.priority === "BLOCCANTE"
                  ? "Serve escalation Board (R4)"
                  : "Serve debito o rientro (R4)"}
              </span>
            )}
            {missingEvidence && (
              <span className="rounded-full border border-warn/30 bg-warn-subtle px-2 py-0.5 text-xs font-medium text-warn">
                Evidenza richiesta
              </span>
            )}
          </div>
          <p className="mt-1 break-words text-sm font-medium text-foreground">{a.title}</p>
          <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
            {a.previous_outcome ? (
              <span className="inline-flex items-center gap-1.5">
                Prec.: <OutcomeBadge outcome={a.previous_outcome} />
              </span>
            ) : (
              <span>Prima valutazione</span>
            )}
            <button
              type="button"
              aria-expanded={fullText}
              onClick={() => setFullText((v) => !v)}
              className="ease-out-soft inline-flex items-center gap-0.5 transition-colors duration-fast hover:text-foreground"
            >
              <ChevronRight
                className={cn(
                  "ease-out-soft size-3.5 transition-transform duration-fast",
                  fullText && "rotate-90",
                )}
                aria-hidden
              />
              Testo integrale
            </button>
            <button
              type="button"
              aria-expanded={detailsOpen}
              onClick={() => setOpen((v) => !v)}
              className="ease-out-soft inline-flex items-center gap-0.5 transition-colors duration-fast hover:text-foreground"
            >
              <ChevronRight
                className={cn(
                  "ease-out-soft size-3.5 transition-transform duration-fast",
                  detailsOpen && "rotate-90",
                )}
                aria-hidden
              />
              Nota, owner, evidenze
              {(note || a.evidences.length > 0) && (
                <span className="ml-1 inline-flex items-center gap-1 rounded-full bg-muted px-1.5 text-2xs">
                  {a.evidences.length > 0 && <Paperclip className="size-3" aria-hidden />}
                  {[note ? "nota" : "", a.evidences.length ? `${a.evidences.length} ev.` : ""]
                    .filter(Boolean)
                    .join(" · ")}
                </span>
              )}
            </button>
          </div>
          {fullText && (
            <p className="mt-2 max-w-3xl break-words rounded-lg bg-sunken p-3 text-sm leading-6">
              {a.full_text}
            </p>
          )}
        </div>

        {editable ? (
          <div
            role="radiogroup"
            aria-label={`Esito di ${a.code}`}
            className="flex w-full shrink-0 overflow-hidden rounded-lg border border-input sm:w-auto"
          >
            {OUTCOMES.map((value) => {
              const meta = OUTCOME_META[value];
              const selected = outcome === value;
              return (
                <button
                  key={value}
                  type="button"
                  role="radio"
                  aria-checked={selected}
                  data-outcome={value}
                  onClick={() => {
                    onChange(a.id, { outcome: value });
                    if (value === "NON_APPLICABILE") setOpen(true);
                  }}
                  className={cn(
                    "ease-out-soft inline-flex flex-1 items-center justify-center gap-1.5 whitespace-nowrap border-r border-input px-2 py-2 text-xs font-medium transition-colors duration-fast last:border-r-0 sm:flex-none sm:px-3",
                    selected
                      ? TONE_CLASSES[meta.tone]
                      : "bg-background text-muted-foreground hover:bg-muted",
                    selected && "font-semibold",
                  )}
                >
                  <meta.icon className="size-3.5" aria-hidden />
                  {meta.label}
                </button>
              );
            })}
          </div>
        ) : (
          <OutcomeBadge outcome={outcome} />
        )}
      </div>

      {detailsOpen && (
        <div className="mt-4 grid gap-5 border-t border-border pt-4 lg:grid-cols-[1.4fr_1fr]">
          <div className="space-y-3">
            <label className="block space-y-1 text-sm">
              <span className="font-medium">
                Nota
                {needsReason && (
                  <span className="ml-1 text-danger">
                    (motivo obbligatorio per «Non applicabile»)
                  </span>
                )}
              </span>
              {editable ? (
                <Textarea
                  className="w-full"
                  rows={3}
                  value={note}
                  aria-invalid={noteError || undefined}
                  onChange={(e) => onChange(a.id, { note: e.target.value })}
                />
              ) : (
                <p className="whitespace-pre-wrap break-words rounded-lg bg-sunken p-3 text-sm">
                  {note || "–"}
                </p>
              )}
              {noteError && (
                <span role="alert" className="block text-xs text-danger">
                  Indica il motivo della non applicabilità (R7).
                </span>
              )}
            </label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="space-y-1 text-sm">
                <span className="font-medium">Owner dell&apos;azione</span>
                {editable ? (
                  <Select
                    className="w-full"
                    value={owner ?? ""}
                    onChange={(e) => onChange(a.id, { action_owner: e.target.value || null })}
                  >
                    <option value="">Nessuno</option>
                    {persons.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.full_name}
                      </option>
                    ))}
                  </Select>
                ) : (
                  <p className="text-sm">{a.action_owner_name ?? "–"}</p>
                )}
              </label>
              <label className="space-y-1 text-sm">
                <span className="font-medium">Rientro entro</span>
                {editable ? (
                  <Input
                    type="date"
                    className="w-full"
                    value={due ?? ""}
                    onChange={(e) => onChange(a.id, { due_date: e.target.value || null })}
                  />
                ) : (
                  <p className="text-sm">{formatDate(a.due_date)}</p>
                )}
              </label>
            </div>
          </div>
          <div className="space-y-4">
            {outcome === "NON_CONFORME" && (
              <RowGovernance
                assessment={a}
                dueDate={due ?? null}
                editable={editable}
                persons={persons}
                onChanged={onGovernanceChanged}
              />
            )}
            <EvidencePanel
              assessmentId={a.id}
              code={a.code}
              evidences={a.evidences}
              canAttach={canAttach}
              removal={removal}
              onChanged={onEvidenceChanged}
            />
          </div>
        </div>
      )}
    </li>
  );
}

export const AssessmentRow = memo(AssessmentRowBase);
