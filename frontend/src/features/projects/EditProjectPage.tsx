import { useMutation } from "@tanstack/react-query";
import { ArrowLeft, Loader2, Save } from "lucide-react";
import { useEffect } from "react";
import { FormProvider, useForm } from "react-hook-form";
import { Link, Navigate, useNavigate, useParams } from "react-router-dom";

import { Button, Select } from "@/components/Controls";
import { Field } from "@/components/Field";
import { PageHeader } from "@/components/PageHeader";
import { ErrorState, LoadingState } from "@/components/UiState";
import { useSession } from "@/features/auth/session";
import { api } from "@/lib/api";
import { canEditAnyProject } from "@/lib/permissions";

import { errorMessage, useProject, useRefreshProject } from "./queries";
import type { ProjectDetail } from "./types";
import { commonPayload, valuesFromProject, type ProjectFormValues } from "./wizard/formTypes";
import { StepAnagrafica, StepOrganizzazione, StepPianificazione } from "./wizard/Steps";

const STATUS_OPTIONS: Record<string, { value: string; label: string }[]> = {
  BOZZA: [
    { value: "BOZZA", label: "Bozza" },
    { value: "ATTIVO", label: "Attivo" },
  ],
  ATTIVO: [
    { value: "ATTIVO", label: "Attivo" },
    { value: "SOSPESO", label: "Sospeso" },
  ],
  SOSPESO: [
    { value: "SOSPESO", label: "Sospeso" },
    { value: "ATTIVO", label: "Attivo" },
  ],
};

/** Modifica del progetto: stessi passi anagrafica/organizzazione/pianificazione del wizard. */
export function EditProjectPage() {
  const { projectId } = useParams();
  const project = useProject(projectId);
  if (project.isLoading) return <LoadingState />;
  if (project.isError || !project.data)
    return <ErrorState title="Impossibile caricare il progetto" />;
  if (!project.data.can_edit) return <Navigate to={`/progetti/${project.data.id}`} replace />;
  return <EditForm project={project.data} />;
}

function EditForm({ project }: { project: ProjectDetail }) {
  const navigate = useNavigate();
  const { session } = useSession();
  const refresh = useRefreshProject();
  const form = useForm<ProjectFormValues & { status: string }>({
    defaultValues: { ...valuesFromProject(project), status: project.status },
    mode: "onChange",
  });
  useEffect(
    () => form.reset({ ...valuesFromProject(project), status: project.status }),
    [project, form],
  );

  const save = useMutation({
    mutationFn: (values: ProjectFormValues & { status: string }) =>
      api.patch<ProjectDetail>(`/projects/${project.id}`, {
        ...commonPayload(values),
        ...(canEditAnyProject(session) && values.owner ? { owner: Number(values.owner) } : {}),
        ...(values.status !== project.status ? { status: values.status } : {}),
        expected_version: project.version,
      }),
    onSuccess: async () => {
      await refresh();
      navigate(`/progetti/${project.id}`, { state: { saved: true } });
    },
  });

  const statuses = STATUS_OPTIONS[project.status];

  return (
    <section className="space-y-6">
      <PageHeader
        eyebrow={`Progetto ${project.code}`}
        title="Modifica progetto"
        description={
          project.legacy_sheet_name && !project.managed_in_app
            ? "Dopo il primo salvataggio il progetto sarà gestito in app: il re-import dell'Excel non lo aggiornerà più."
            : "Le modifiche si applicano subito; le sessioni già eseguite non cambiano."
        }
        actions={
          <Link
            to={`/progetti/${project.id}`}
            className="inline-flex min-h-9 items-center gap-2 rounded-md border border-input bg-background px-3 py-2 text-sm font-medium hover:bg-muted"
          >
            <ArrowLeft className="size-4" aria-hidden /> Annulla
          </Link>
        }
      />
      <FormProvider {...form}>
        <form
          noValidate
          onSubmit={(event) => void form.handleSubmit((values) => save.mutate(values))(event)}
          className="space-y-10 rounded-xl border border-border bg-card p-6 shadow-subtle md:p-8"
        >
          <StepAnagrafica showCode={false} />
          <StepOrganizzazione />
          <StepPianificazione withFirstVerification={false} />
          {statuses && (
            <Field
              label="Stato del progetto"
              help="Un progetto sospeso non richiede la prossima verifica. Riattivarlo richiede una verifica pianificata nel futuro (R3). La chiusura segue il flusso dedicato."
              className="max-w-xs"
            >
              <Select className="w-full" {...form.register("status")}>
                {statuses.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </Select>
            </Field>
          )}
          {save.isError && (
            <p role="alert" className="rounded-lg bg-danger-subtle p-3 text-sm text-danger">
              {errorMessage(save.error)}
            </p>
          )}
          <div className="flex justify-end border-t border-border pt-5">
            <Button type="submit" variant="primary" disabled={save.isPending}>
              {save.isPending ? (
                <Loader2 className="size-4 animate-spin" aria-hidden />
              ) : (
                <Save className="size-4" aria-hidden />
              )}
              Salva modifiche
            </Button>
          </div>
        </form>
      </FormProvider>
    </section>
  );
}
