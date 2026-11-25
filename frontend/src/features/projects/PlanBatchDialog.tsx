import * as Dialog from "@radix-ui/react-dialog";
import { useMutation } from "@tanstack/react-query";
import { CalendarPlus, Loader2 } from "lucide-react";
import { useState } from "react";

import { Button, Input } from "@/components/Controls";
import { api } from "@/lib/api";
import { addDaysIso, formatDate, todayIso } from "@/lib/dates";

import { errorMessage, useRefreshProject } from "./queries";
import type { ProjectRow } from "./types";

interface BatchResult {
  results: {
    project: string;
    code: string;
    ok: boolean;
    error: string | null;
    planned_date?: string;
  }[];
  planned: number;
  failed: number;
}

/** IL-024: pianifica in blocco la prossima verifica dei progetti che ne sono privi (R3). */
export function PlanBatchDialog({ candidates }: { candidates: ProjectRow[] }) {
  const refresh = useRefreshProject();
  const [open, setOpen] = useState(false);
  const [common, setCommon] = useState(addDaysIso(todayIso(), 14));
  const [selected, setSelected] = useState<Record<string, boolean>>({});
  const [dates, setDates] = useState<Record<string, string>>({});

  const dateOf = (id: string) => dates[id] ?? common;
  const chosen = candidates.filter((p) => selected[p.id] ?? true);
  const invalid = chosen.filter((p) => !dateOf(p.id) || dateOf(p.id) < todayIso());

  const run = useMutation({
    mutationFn: () =>
      api.post<BatchResult>("/projects/plan-batch", {
        items: chosen.map((p) => ({ project: p.id, planned_date: dateOf(p.id) })),
      }),
    onSuccess: () => refresh(),
  });

  return (
    <Dialog.Root
      open={open}
      onOpenChange={(value) => {
        if (value) run.reset();
        setOpen(value);
      }}
    >
      <Dialog.Trigger asChild>
        <Button type="button" variant="secondary" disabled={candidates.length === 0}>
          <CalendarPlus className="size-4" aria-hidden /> Pianifica verifiche
          {candidates.length > 0 && (
            <span className="rounded-full bg-danger-subtle px-1.5 text-xs text-danger">
              {candidates.length}
            </span>
          )}
        </Button>
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 animate-fade-in bg-black/50" />
        <Dialog.Content className="fixed left-1/2 top-1/2 z-50 max-h-[90dvh] w-[min(46rem,calc(100vw-2rem))] -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-xl border border-border bg-card p-6 shadow-raised">
          <Dialog.Title className="text-lg font-semibold">Pianifica verifiche</Dialog.Title>
          <Dialog.Description className="mt-1 text-sm text-muted-foreground">
            Progetti attivi senza una prossima verifica valida (R3). Per chi non ha una sessione
            aperta ne viene creata una con gli esiti dell&apos;ultima eseguita; una verifica scaduta
            viene riprogrammata.
          </Dialog.Description>

          {run.data ? (
            <div className="mt-5 space-y-3" data-testid="batch-result">
              <p className="text-sm font-medium">
                {run.data.planned} pianificate · {run.data.failed} non pianificate
              </p>
              <ul className="divide-y divide-border rounded-lg border border-border text-sm">
                {run.data.results.map((r) => (
                  <li key={r.project} className="flex items-center justify-between gap-3 px-3 py-2">
                    <span className="font-mono">{r.code}</span>
                    <span className={r.ok ? "text-ok" : "text-danger"}>
                      {r.ok ? `Pianificata per il ${formatDate(r.planned_date)}` : r.error}
                    </span>
                  </li>
                ))}
              </ul>
              <div className="flex justify-end">
                <Button type="button" variant="primary" onClick={() => setOpen(false)}>
                  Chiudi
                </Button>
              </div>
            </div>
          ) : (
            <>
              <label className="mt-5 flex items-center gap-3 text-sm">
                <span className="font-medium">Data per tutti</span>
                <Input
                  type="date"
                  min={todayIso()}
                  value={common}
                  onChange={(e) => {
                    setCommon(e.target.value);
                    setDates({});
                  }}
                />
              </label>
              <ul
                className="mt-4 divide-y divide-border rounded-lg border border-border"
                aria-label="Progetti da pianificare"
              >
                {candidates.map((p) => (
                  <li key={p.id} className="flex flex-wrap items-center gap-3 px-3 py-2 text-sm">
                    <Input
                      type="checkbox"
                      aria-label={`Includi ${p.code}`}
                      checked={selected[p.id] ?? true}
                      onChange={(e) => setSelected((cur) => ({ ...cur, [p.id]: e.target.checked }))}
                    />
                    <span className="font-mono">{p.code}</span>
                    <span className="min-w-0 flex-1 truncate">{p.name}</span>
                    <span className="text-xs text-muted-foreground">
                      {p.next_verification.state === "SCADUTA"
                        ? `scaduta il ${formatDate(p.next_verification.date)}`
                        : "senza verifica"}
                    </span>
                    <Input
                      type="date"
                      aria-label={`Data per ${p.code}`}
                      min={todayIso()}
                      value={dateOf(p.id)}
                      onChange={(e) => setDates((cur) => ({ ...cur, [p.id]: e.target.value }))}
                    />
                  </li>
                ))}
              </ul>
              {run.isError && (
                <p
                  role="alert"
                  className="mt-3 rounded-lg bg-danger-subtle p-3 text-sm text-danger"
                >
                  {errorMessage(run.error)}
                </p>
              )}
              <div className="mt-5 flex items-center justify-between gap-3">
                <span className="text-sm text-muted-foreground">
                  {chosen.length} progetti selezionati
                </span>
                <div className="flex gap-3">
                  <Button type="button" variant="secondary" onClick={() => setOpen(false)}>
                    Annulla
                  </Button>
                  <Button
                    type="button"
                    variant="primary"
                    disabled={chosen.length === 0 || invalid.length > 0 || run.isPending}
                    onClick={() => run.mutate()}
                  >
                    {run.isPending && <Loader2 className="size-4 animate-spin" aria-hidden />}
                    Pianifica {chosen.length}
                  </Button>
                </div>
              </div>
            </>
          )}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
