import * as Dialog from "@radix-ui/react-dialog";
import { useMutation } from "@tanstack/react-query";
import { Loader2, SlidersHorizontal } from "lucide-react";
import { useState } from "react";

import { Button, Input, Textarea } from "@/components/Controls";
import { StatusBadge } from "@/components/StatusBadge";
import { api } from "@/lib/api";
import { SCOPE_LABEL } from "@/lib/sessions";
import { cn } from "@/lib/utils";

import { errorMessage, useRefreshProject } from "./queries";
import type { ProjectDetail } from "./types";

interface Choice {
  applicable: boolean;
  na_reason: string;
}

/** IL-023: applicabilità dei controlli dal progetto. Vale dalla sessione successiva. */
export function ApplicabilityDialog({ project }: { project: ProjectDetail }) {
  const refresh = useRefreshProject();
  const [open, setOpen] = useState(false);
  const initial = () =>
    Object.fromEntries(
      project.controls.map((c) => [
        c.definition,
        { applicable: c.applicable, na_reason: c.na_reason },
      ]),
    ) as Record<string, Choice>;
  const [choices, setChoices] = useState<Record<string, Choice>>(initial);
  const [touched, setTouched] = useState(false);

  const changed = project.controls.filter((c) => {
    const choice = choices[c.definition];
    return (
      choice &&
      (choice.applicable !== c.applicable ||
        (!choice.applicable && choice.na_reason.trim() !== c.na_reason))
    );
  });
  const missing = changed.filter(
    (c) => !choices[c.definition]?.applicable && !choices[c.definition]?.na_reason.trim(),
  );

  const save = useMutation({
    mutationFn: () =>
      api.patch(`/projects/${project.id}/controls`, {
        items: changed.map((c) => ({
          definition: c.definition,
          applicable: choices[c.definition]?.applicable,
          na_reason: choices[c.definition]?.na_reason.trim() ?? "",
        })),
        expected_version: project.version,
      }),
    onSuccess: async () => {
      await refresh();
      setOpen(false);
    },
  });

  return (
    <Dialog.Root
      open={open}
      onOpenChange={(value) => {
        if (value) {
          setChoices(initial());
          setTouched(false);
          save.reset();
        }
        setOpen(value);
      }}
    >
      <Dialog.Trigger asChild>
        <Button type="button" variant="secondary">
          <SlidersHorizontal className="size-4" aria-hidden /> Modifica applicabilità
        </Button>
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 animate-fade-in bg-black/50" />
        <Dialog.Content className="fixed left-1/2 top-1/2 z-50 max-h-[90dvh] w-[min(46rem,calc(100vw-2rem))] -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-xl border border-border bg-card p-6 shadow-raised">
          <Dialog.Title className="text-lg font-semibold">Applicabilità dei controlli</Dialog.Title>
          <Dialog.Description className="mt-1 text-sm text-muted-foreground">
            La modifica vale dalla sessione successiva: le sessioni già eseguite non cambiano. Un
            controllo non applicabile richiede il motivo (R7). Ogni variazione finisce in audit.
          </Dialog.Description>
          <ul className="mt-4 divide-y divide-border rounded-lg border border-border">
            {project.controls.map((c) => {
              const choice = choices[c.definition] ?? {
                applicable: c.applicable,
                na_reason: c.na_reason,
              };
              return (
                <li key={c.id} className={cn("p-3", !choice.applicable && "bg-muted/40")}>
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="min-w-0">
                      <p className="flex flex-wrap items-center gap-2 text-sm">
                        <span className="font-mono font-semibold">{c.code}</span>
                        <StatusBadge status={c.priority} />
                        <span className="text-xs text-muted-foreground">
                          {SCOPE_LABEL[c.scope] ?? c.scope}
                        </span>
                      </p>
                      <p className="text-sm">{c.title}</p>
                    </div>
                    <label className="flex shrink-0 cursor-pointer items-center gap-2 text-sm">
                      <Input
                        type="checkbox"
                        aria-label={`${c.code} applicabile`}
                        checked={choice.applicable}
                        onChange={(e) =>
                          setChoices((cur) => ({
                            ...cur,
                            [c.definition]: {
                              applicable: e.target.checked,
                              na_reason: e.target.checked ? "" : choice.na_reason,
                            },
                          }))
                        }
                      />
                      Applicabile
                    </label>
                  </div>
                  {!choice.applicable && (
                    <label className="mt-2 block space-y-1 text-sm">
                      <span className="font-medium">
                        Motivo della non applicabilità di {c.code}
                      </span>
                      <Textarea
                        rows={2}
                        className="w-full"
                        value={choice.na_reason}
                        aria-invalid={touched && !choice.na_reason.trim() ? true : undefined}
                        onChange={(e) =>
                          setChoices((cur) => ({
                            ...cur,
                            [c.definition]: { ...choice, na_reason: e.target.value },
                          }))
                        }
                      />
                    </label>
                  )}
                </li>
              );
            })}
          </ul>
          {touched && missing.length > 0 && (
            <p role="alert" className="mt-3 text-sm text-danger">
              Indica il motivo per: {missing.map((c) => c.code).join(", ")} (R7).
            </p>
          )}
          {save.isError && (
            <p role="alert" className="mt-3 rounded-lg bg-danger-subtle p-3 text-sm text-danger">
              {errorMessage(save.error)}
            </p>
          )}
          <div className="mt-5 flex items-center justify-between gap-3">
            <span className="text-sm text-muted-foreground">
              {changed.length} {changed.length === 1 ? "modifica" : "modifiche"}
            </span>
            <div className="flex gap-3">
              <Button
                type="button"
                variant="secondary"
                onClick={() => setOpen(false)}
                disabled={save.isPending}
              >
                Annulla
              </Button>
              <Button
                type="button"
                variant="primary"
                disabled={changed.length === 0 || save.isPending}
                onClick={() => {
                  setTouched(true);
                  if (missing.length === 0) save.mutate();
                }}
              >
                {save.isPending && <Loader2 className="size-4 animate-spin" aria-hidden />}
                Salva applicabilità
              </Button>
            </div>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
