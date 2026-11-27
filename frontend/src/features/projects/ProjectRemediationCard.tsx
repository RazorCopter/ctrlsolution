import { useMutation } from "@tanstack/react-query";
import { AlertTriangle, Check, Loader2 } from "lucide-react";
import { useEffect, useMemo, useState, type FormEvent } from "react";

import { Button, Input, Select } from "@/components/Controls";
import { Field } from "@/components/Field";
import { SearchSelect, type SearchOption } from "@/components/SearchSelect";
import { useToast } from "@/components/Toast";
import { useSession } from "@/features/auth/session";
import { api } from "@/lib/api";
import { addDaysIso, todayIso } from "@/lib/dates";
import { canEditAnyProject } from "@/lib/permissions";
import { PROJECT_TYPE_LABEL } from "@/lib/sessions";

import { errorMessage, useArchitects, useOffices, usePersons, useRefreshProject } from "./queries";
import { MISSING_FIELD_LABEL, missingProjectFields, type MissingFieldKey } from "./remediation";
import type { ProjectDetail } from "./types";

interface RemediationValues {
  change_office: string;
  pm: string;
  owner: string;
  type: string;
  golive_planned_date: string;
  next_verification: string;
}

interface PlanBatchResponse {
  results: { project: string; ok: boolean; error: string | null }[];
}

/**
 * Form di bonifica dinamico mostrato nella scheda progetto quando mancano informazioni
 * obbligatorie (anagrafica, go-live IL-035 o prossima verifica R3/IL-024).
 */
export function ProjectRemediationCard({
  project,
  onSuccess,
}: {
  project: ProjectDetail;
  onSuccess?: () => void;
}) {
  const { session } = useSession();
  const { toast } = useToast();
  const refresh = useRefreshProject();
  const missing = useMemo(() => missingProjectFields(project), [project]);
  const canAssignOwner = canEditAnyProject(session);

  const editableFields = useMemo(
    () =>
      missing.filter((key) => {
        if (key === "owner") return project.can_edit && canAssignOwner;
        if (key === "next_verification") return project.can_execute;
        return project.can_edit;
      }),
    [missing, project.can_edit, project.can_execute, canAssignOwner],
  );

  const lockedFields = useMemo(
    () => missing.filter((key) => !editableFields.includes(key)),
    [missing, editableFields],
  );

  const needsOffices = editableFields.includes("change_office");
  const needsPm = editableFields.includes("pm");
  const needsArchitects = editableFields.includes("owner");

  const officesQuery = useOffices();
  const personsQuery = usePersons();
  const architectsQuery = useArchitects();

  const officeOptions: SearchOption[] = useMemo(
    () =>
      needsOffices
        ? (officesQuery.data ?? []).map((o) => ({
            value: o.id,
            label: o.name,
            group: o.kind === "INTERNO" ? "Interno" : "Fornitore",
            description: o.supplier_name ?? undefined,
          }))
        : [],
    [needsOffices, officesQuery.data],
  );

  const pmOptions: SearchOption[] = useMemo(
    () =>
      needsPm
        ? (personsQuery.data ?? [])
            .filter((p) => p.kind === "PM")
            .map((p) => ({ value: p.id, label: p.full_name }))
        : [],
    [needsPm, personsQuery.data],
  );

  const architectOptions: SearchOption[] = useMemo(
    () =>
      needsArchitects
        ? (architectsQuery.data ?? []).map((a) => ({
            value: String(a.id),
            label: a.full_name || a.username,
            description: a.username,
          }))
        : [],
    [needsArchitects, architectsQuery.data],
  );

  const [values, setValues] = useState<RemediationValues>({
    change_office: "",
    pm: "",
    owner: "",
    type: "",
    golive_planned_date: "",
    next_verification: addDaysIso(todayIso(), 14),
  });
  const [fieldErrors, setFieldErrors] = useState<Partial<Record<MissingFieldKey, string>>>({});

  useEffect(() => {
    setValues({
      change_office: "",
      pm: "",
      owner: "",
      type: "",
      golive_planned_date: "",
      next_verification: addDaysIso(todayIso(), 14),
    });
    setFieldErrors({});
  }, [project.id, project.version]);

  const submit = useMutation({
    mutationFn: async (current: RemediationValues) => {
      const patchBody: Record<string, unknown> = {};
      if (editableFields.includes("change_office") && current.change_office) {
        patchBody.change_office = current.change_office;
      }
      if (editableFields.includes("pm") && current.pm) {
        patchBody.pm = current.pm;
      }
      if (editableFields.includes("owner") && current.owner) {
        patchBody.owner = Number(current.owner);
      }
      if (editableFields.includes("type") && current.type) {
        patchBody.type = current.type;
      }
      if (editableFields.includes("golive_planned_date") && current.golive_planned_date) {
        patchBody.golive_planned_date = current.golive_planned_date;
      }

      if (Object.keys(patchBody).length > 0) {
        await api.patch<ProjectDetail>(`/projects/${project.id}`, {
          ...patchBody,
          expected_version: project.version,
        });
      }

      if (editableFields.includes("next_verification") && current.next_verification) {
        const res = await api.post<PlanBatchResponse>("/projects/plan-batch", {
          items: [{ project: project.id, planned_date: current.next_verification }],
        });
        const outcome = res.results[0];
        if (outcome && !outcome.ok) {
          throw new Error(outcome.error || "Impossibile pianificare la prossima verifica.");
        }
      }
    },
    onSuccess: async () => {
      await refresh();
      toast({
        tone: "ok",
        title: "Bonifica completata",
        description: `Dati obbligatori di ${project.code} aggiornati.`,
      });
      onSuccess?.();
    },
  });

  if (missing.length === 0) return null;

  const setField = <K extends keyof RemediationValues>(key: K, value: RemediationValues[K]) => {
    setValues((prev) => ({ ...prev, [key]: value }));
    setFieldErrors((prev) => {
      if (!prev[key]) return prev;
      const next = { ...prev };
      delete next[key];
      return next;
    });
  };

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const nextErrors: Partial<Record<MissingFieldKey, string>> = {};
    for (const key of editableFields) {
      if (!values[key].trim()) {
        nextErrors[key] = `Compila «${MISSING_FIELD_LABEL[key]}».`;
      }
    }
    if (Object.keys(nextErrors).length > 0) {
      setFieldErrors(nextErrors);
      return;
    }
    submit.mutate(values);
  }

  return (
    <section
      aria-label="Bonifica dati mancanti del progetto"
      data-testid="project-remediation"
      className="rounded-2xl border border-warn/40 bg-warn-subtle/40 p-5 shadow-subtle"
    >
      <div className="flex items-start gap-3">
        <AlertTriangle className="mt-0.5 size-5 shrink-0 text-warn" aria-hidden />
        <div className="min-w-0 flex-1 space-y-4">
          <div>
            <h2 className="text-base font-semibold text-foreground">
              Bonifica dati obbligatori ({missing.length}{" "}
              {missing.length === 1 ? "informazione mancante" : "informazioni mancanti"})
            </h2>
            <p className="mt-1 text-sm text-muted-foreground">
              Questo progetto presenta informazioni essenziali non ancora censite. Completale qui
              per rimuovere le anomalie di anagrafica, readiness e pianificazione.
            </p>
          </div>

          {editableFields.length > 0 ? (
            <form onSubmit={handleSubmit} noValidate className="space-y-4">
              <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                {editableFields.includes("change_office") && (
                  <Field
                    label={MISSING_FIELD_LABEL.change_office}
                    required
                    error={fieldErrors.change_office}
                  >
                    <SearchSelect
                      options={officeOptions}
                      value={values.change_office}
                      onChange={(val) => setField("change_office", val)}
                      placeholder="Seleziona ufficio…"
                    />
                  </Field>
                )}

                {editableFields.includes("pm") && (
                  <Field label={MISSING_FIELD_LABEL.pm} required error={fieldErrors.pm}>
                    <SearchSelect
                      options={pmOptions}
                      value={values.pm}
                      onChange={(val) => setField("pm", val)}
                      placeholder="Seleziona Project Manager…"
                    />
                  </Field>
                )}

                {editableFields.includes("owner") && (
                  <Field label={MISSING_FIELD_LABEL.owner} required error={fieldErrors.owner}>
                    <SearchSelect
                      options={architectOptions}
                      value={values.owner}
                      onChange={(val) => setField("owner", val)}
                      placeholder="Seleziona architetto…"
                    />
                  </Field>
                )}

                {editableFields.includes("type") && (
                  <Field label={MISSING_FIELD_LABEL.type} required error={fieldErrors.type}>
                    <Select
                      aria-label={MISSING_FIELD_LABEL.type}
                      value={values.type}
                      onChange={(e) => setField("type", e.target.value)}
                      className="w-full"
                    >
                      <option value="">Seleziona tipologia…</option>
                      {Object.entries(PROJECT_TYPE_LABEL).map(([val, label]) => (
                        <option key={val} value={val}>
                          {label}
                        </option>
                      ))}
                    </Select>
                  </Field>
                )}

                {editableFields.includes("golive_planned_date") && (
                  <Field
                    label={MISSING_FIELD_LABEL.golive_planned_date}
                    required
                    error={fieldErrors.golive_planned_date}
                  >
                    <Input
                      type="date"
                      aria-label={MISSING_FIELD_LABEL.golive_planned_date}
                      value={values.golive_planned_date}
                      onChange={(e) => setField("golive_planned_date", e.target.value)}
                      className="w-full"
                    />
                  </Field>
                )}

                {editableFields.includes("next_verification") && (
                  <Field
                    label={MISSING_FIELD_LABEL.next_verification}
                    required
                    error={fieldErrors.next_verification}
                  >
                    <Input
                      type="date"
                      min={todayIso()}
                      aria-label={MISSING_FIELD_LABEL.next_verification}
                      value={values.next_verification}
                      onChange={(e) => setField("next_verification", e.target.value)}
                      className="w-full"
                    />
                  </Field>
                )}
              </div>

              {lockedFields.length > 0 && (
                <p className="text-xs text-muted-foreground">
                  Altri campi mancanti riservati a Lead/Admin:{" "}
                  <strong>{lockedFields.map((k) => MISSING_FIELD_LABEL[k]).join(", ")}</strong>.
                </p>
              )}

              {submit.isError && (
                <p role="alert" className="rounded-lg bg-danger-subtle p-3 text-sm text-danger">
                  {submit.error instanceof Error && !(submit.error as { problem?: unknown }).problem
                    ? submit.error.message
                    : errorMessage(submit.error)}
                </p>
              )}

              <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                {project.legacy_sheet_name && !project.managed_in_app ? (
                  <p className="text-xs text-muted-foreground">
                    Al salvataggio il progetto passerà in gestione applicativa (il re-import Excel
                    non sovrascriverà più i dati).
                  </p>
                ) : (
                  <span />
                )}
                <Button type="submit" variant="primary" disabled={submit.isPending}>
                  {submit.isPending ? (
                    <>
                      <Loader2 className="size-4 animate-spin" aria-hidden /> Salvataggio…
                    </>
                  ) : (
                    <>
                      <Check className="size-4" aria-hidden /> Salva e bonifica
                    </>
                  )}
                </Button>
              </div>
            </form>
          ) : (
            <ul className="flex flex-wrap gap-2 text-xs">
              {missing.map((key) => (
                <li
                  key={key}
                  className="rounded-full border border-warn/40 bg-card px-2.5 py-1 font-medium text-foreground"
                >
                  {MISSING_FIELD_LABEL[key]}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </section>
  );
}
