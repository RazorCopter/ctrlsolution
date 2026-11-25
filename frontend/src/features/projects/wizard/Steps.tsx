import { Plus, Trash2 } from "lucide-react";
import { useEffect, useMemo } from "react";
import { Controller, useFieldArray, useFormContext } from "react-hook-form";

import { Button, Input, Select, Textarea } from "@/components/Controls";
import { Field } from "@/components/Field";
import { SearchSelect, type SearchOption } from "@/components/SearchSelect";
import { StatusBadge } from "@/components/StatusBadge";
import { useSession } from "@/features/auth/session";
import { addDaysIso, todayIso } from "@/lib/dates";
import { canEditAnyProject } from "@/lib/permissions";
import { PROJECT_TYPE_LABEL, SCOPE_LABEL } from "@/lib/sessions";
import { cn } from "@/lib/utils";

import {
  useArchitects,
  useCatalogVersions,
  useOffices,
  usePersons,
  useSuppliers,
} from "../queries";
import type { ProjectFormValues } from "./formTypes";

const LINK_KINDS = [
  { value: "RFC", label: "RFC" },
  { value: "REPO", label: "Repository" },
  { value: "SHAREPOINT", label: "SharePoint" },
  { value: "ALTRO", label: "Altro" },
];

const required = (message: string) => ({
  validate: (value: unknown) => (typeof value === "string" && value.trim() ? true : message),
});

function StepHeading({ title, children }: { title: string; children?: string }) {
  return (
    <div className="mb-6">
      <h2 className="text-lg font-semibold tracking-tight">{title}</h2>
      {children && <p className="mt-1 text-sm text-muted-foreground">{children}</p>}
    </div>
  );
}

// ── 1 · Anagrafica ─────────────────────────────────────────────────────────

export function StepAnagrafica({ showCode = true }: { showCode?: boolean }) {
  const {
    register,
    control,
    formState: { errors },
  } = useFormContext<ProjectFormValues>();
  const links = useFieldArray({ control, name: "links" });
  return (
    <div className="space-y-6">
      <StepHeading title="Anagrafica del progetto">
        Nome e descrizione con cui il progetto compare in portafoglio, nelle sessioni e nei report.
      </StepHeading>
      <div className="grid gap-5 md:grid-cols-2">
        {showCode && (
          <Field
            label="Codice progetto"
            description="Assegnato al salvataggio nel formato SOL-AAAA-NNN."
          >
            <Input className="w-full" value="Generato automaticamente" readOnly disabled />
          </Field>
        )}
        <Field
          label="ID demand"
          description="Facoltativo: riferimento libero al demand o al PPM."
          error={errors.demand_id?.message}
        >
          <Input className="w-full" {...register("demand_id", { maxLength: 60 })} />
        </Field>
        <Field
          label="Nome progetto"
          required
          error={errors.name?.message}
          className="md:col-span-2"
        >
          <Input
            className="w-full"
            {...register("name", {
              ...required("Il nome del progetto è obbligatorio."),
              maxLength: 250,
            })}
          />
        </Field>
        <Field label="Descrizione" className="md:col-span-2" error={errors.description?.message}>
          <Textarea className="w-full" rows={4} {...register("description")} />
        </Field>
        <Field
          label="Tipologia"
          help="Business: progetto richiesto da una funzione di business. IT x IT: iniziativa interna all'IT."
        >
          <Select className="w-full" {...register("type")}>
            <option value="">Non indicata</option>
            {Object.entries(PROJECT_TYPE_LABEL).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
        </Field>
      </div>

      <fieldset className="space-y-3">
        <legend className="text-sm font-medium">Riferimenti</legend>
        <p className="text-xs text-muted-foreground">
          RFC, repository o cartelle SharePoint del progetto (facoltativi).
        </p>
        {links.fields.map((field, index) => (
          <div
            key={field.id}
            className="grid gap-2 rounded-lg border border-border p-3 md:grid-cols-[9rem_1fr_1.4fr_auto]"
          >
            <Select
              aria-label={`Tipo riferimento ${index + 1}`}
              {...register(`links.${index}.kind`)}
            >
              {LINK_KINDS.map((kind) => (
                <option key={kind.value} value={kind.value}>
                  {kind.label}
                </option>
              ))}
            </Select>
            <Input
              aria-label={`Etichetta riferimento ${index + 1}`}
              placeholder="Etichetta"
              {...register(`links.${index}.label`)}
            />
            <div className="min-w-0">
              <Input
                type="url"
                className="w-full"
                aria-label={`Indirizzo riferimento ${index + 1}`}
                aria-invalid={errors.links?.[index]?.url ? true : undefined}
                placeholder="https://…"
                {...register(`links.${index}.url`, {
                  validate: (value) =>
                    !value || /^https?:\/\//i.test(value) || "Indirizzo non valido (http/https).",
                })}
              />
              {errors.links?.[index]?.url && (
                <p role="alert" className="mt-1 text-xs text-danger">
                  {errors.links[index]?.url?.message}
                </p>
              )}
            </div>
            <Button
              type="button"
              variant="secondary"
              aria-label={`Rimuovi riferimento ${index + 1}`}
              onClick={() => links.remove(index)}
            >
              <Trash2 className="size-4" aria-hidden />
            </Button>
          </div>
        ))}
        <Button
          type="button"
          variant="secondary"
          onClick={() => links.append({ kind: "RFC", label: "", url: "" })}
        >
          <Plus className="size-4" aria-hidden /> Aggiungi riferimento
        </Button>
      </fieldset>
    </div>
  );
}

// ── 2 · Organizzazione ─────────────────────────────────────────────────────

export function StepOrganizzazione() {
  const {
    control,
    watch,
    formState: { errors },
  } = useFormContext<ProjectFormValues>();
  const { session } = useSession();
  const offices = useOffices();
  const persons = usePersons();
  const suppliers = useSuppliers();
  const architects = useArchitects();
  const canAssign = canEditAnyProject(session);
  const owner = watch("owner");

  const officeOptions = useMemo<SearchOption[]>(
    () =>
      (offices.data ?? []).map((o) => ({
        value: o.id,
        label: o.name,
        group: o.kind === "FORNITORE" ? "Fornitori" : "Uffici interni",
      })),
    [offices.data],
  );
  const officeSorted = useMemo(
    () =>
      [...officeOptions].sort(
        (a, b) =>
          (a.group ?? "").localeCompare(b.group ?? "", "it") * -1 ||
          a.label.localeCompare(b.label, "it"),
      ),
    [officeOptions],
  );
  const pmOptions = useMemo<SearchOption[]>(
    () =>
      (persons.data ?? [])
        .filter((p) => p.kind === "PM")
        .map((p) => ({ value: p.id, label: p.full_name })),
    [persons.data],
  );
  const architectOptions = useMemo<SearchOption[]>(
    () => (architects.data ?? []).map((a) => ({ value: String(a.id), label: a.full_name })),
    [architects.data],
  );

  return (
    <div className="space-y-6">
      <StepHeading title="Organizzazione">
        Chi segue il progetto e a quale ufficio fa capo. L&apos;ufficio e il PM verranno fotografati
        in ogni sessione eseguita.
      </StepHeading>
      <div className="grid gap-5 md:grid-cols-2">
        <Field
          label="Ufficio Change"
          required
          error={errors.change_office?.message}
          help="Ufficio (o fornitore) responsabile del change. Cerca per nome: l'anagrafica ha oltre 250 voci."
          className="md:col-span-2"
        >
          {(a11y) => (
            <Controller
              control={control}
              name="change_office"
              rules={required("Seleziona l'Ufficio Change.")}
              render={({ field }) => (
                <SearchSelect
                  {...a11y}
                  options={officeSorted}
                  value={field.value}
                  onChange={field.onChange}
                  placeholder="Cerca un ufficio…"
                />
              )}
            />
          )}
        </Field>
        <Field
          label="Project Manager"
          description="Se non è ancora noto, il progetto risulta «PM da completare»."
        >
          {(a11y) => (
            <Controller
              control={control}
              name="pm"
              render={({ field }) => (
                <SearchSelect
                  {...a11y}
                  options={pmOptions}
                  value={field.value}
                  onChange={field.onChange}
                  clearable
                  placeholder="Cerca un PM…"
                />
              )}
            />
          )}
        </Field>
        <Field
          label="Architetto responsabile"
          required
          error={errors.owner?.message}
          description={
            canAssign
              ? undefined
              : "Il progetto viene censito a tuo nome: solo un Lead può assegnarlo ad altri."
          }
          help="Owner del progetto: è l'architetto che pianifica ed esegue le sessioni."
        >
          {(a11y) => (
            <Controller
              control={control}
              name="owner"
              rules={required("Seleziona l'architetto responsabile.")}
              render={({ field }) => (
                <SearchSelect
                  {...a11y}
                  options={architectOptions}
                  value={field.value}
                  onChange={field.onChange}
                  disabled={!canAssign}
                  placeholder="Cerca un architetto…"
                />
              )}
            />
          )}
        </Field>
        <Field
          label="Co-architetti"
          help="Possono modificare il progetto ed eseguire le sessioni insieme all'owner."
        >
          {(a11y) => (
            <Controller
              control={control}
              name="co_architects"
              render={({ field }) => (
                <SearchSelect
                  {...a11y}
                  multiple
                  options={architectOptions.filter((o) => o.value !== owner)}
                  value={field.value}
                  onChange={field.onChange}
                  placeholder="Aggiungi co-architetti…"
                />
              )}
            />
          )}
        </Field>
        <Field label="Fornitori coinvolti">
          {(a11y) => (
            <Controller
              control={control}
              name="suppliers"
              render={({ field }) => (
                <SearchSelect
                  {...a11y}
                  multiple
                  options={(suppliers.data ?? []).map((s) => ({ value: s.id, label: s.name }))}
                  value={field.value}
                  onChange={field.onChange}
                  placeholder="Aggiungi fornitori…"
                />
              )}
            />
          )}
        </Field>
      </div>
    </div>
  );
}

// ── 3 · Pianificazione ─────────────────────────────────────────────────────

export function StepPianificazione({
  withFirstVerification = true,
}: {
  withFirstVerification?: boolean;
}) {
  const {
    register,
    getValues,
    formState: { errors },
  } = useFormContext<ProjectFormValues>();
  const today = todayIso();
  return (
    <div className="space-y-6">
      <StepHeading title="Pianificazione">
        Le date del progetto e la prima verifica di aderenza.
      </StepHeading>
      <div className="grid gap-5 md:grid-cols-3">
        <Field label="Avvio progetto" error={errors.start_date?.message}>
          <Input type="date" className="w-full" {...register("start_date")} />
        </Field>
        <Field label="Go-live previsto" error={errors.golive_planned_date?.message}>
          <Input
            type="date"
            className="w-full"
            {...register("golive_planned_date", {
              validate: (value) =>
                !value ||
                !getValues("start_date") ||
                value >= getValues("start_date") ||
                "Il go-live non può precedere l'avvio.",
            })}
          />
        </Field>
        <Field label="Fine prevista" error={errors.end_planned_date?.message}>
          <Input
            type="date"
            className="w-full"
            {...register("end_planned_date", {
              validate: (value) => {
                const golive = getValues("golive_planned_date") || getValues("start_date");
                return (
                  !value || !golive || value >= golive || "La fine non può precedere il go-live."
                );
              },
            })}
          />
        </Field>
      </div>
      {withFirstVerification && (
        <div className="rounded-xl border border-accent/30 bg-accent-subtle/50 p-5">
          <Field
            label="Data della prima verifica"
            required
            error={errors.first_verification_date?.message}
            help="Regola R3: un progetto attivo ha sempre una prossima verifica. La sessione viene pianificata subito e, quando la esegui, ti verrà chiesta la successiva."
            description="Verrà creata la sessione #1 in stato «Pianificata»."
            className="max-w-xs"
          >
            <Input
              type="date"
              className="w-full"
              min={today}
              {...register("first_verification_date", {
                validate: (value) =>
                  !value
                    ? "La data della prima verifica è obbligatoria."
                    : value < today
                      ? "La prima verifica non può essere nel passato."
                      : true,
              })}
            />
          </Field>
          <div className="mt-3 flex flex-wrap gap-2 text-xs text-muted-foreground">
            Suggerimenti:
            {[14, 30, 60].map((days) => (
              <QuickDate key={days} days={days} />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function QuickDate({ days }: { days: number }) {
  const { setValue } = useFormContext<ProjectFormValues>();
  return (
    <button
      type="button"
      className="rounded-full border border-border bg-background px-2.5 py-0.5 hover:bg-muted hover:text-foreground"
      onClick={() =>
        setValue("first_verification_date", addDaysIso(todayIso(), days), {
          shouldValidate: true,
          shouldDirty: true,
        })
      }
    >
      tra {days} giorni
    </button>
  );
}

// ── 4 · Catalogo e applicabilità ───────────────────────────────────────────

export function StepCatalogo() {
  const { register, control, watch, setValue, getValues } = useFormContext<ProjectFormValues>();
  const versions = useCatalogVersions();
  const versionId = watch("catalog_version");
  const version = versions.data?.find((v) => v.id === versionId);
  const controls = watch("controls");

  // versione di default = la più recente pubblicata
  useEffect(() => {
    if (!versionId && versions.data?.[0]) setValue("catalog_version", versions.data[0].id);
  }, [versionId, versions.data, setValue]);

  // ogni controllo parte «applicabile»
  useEffect(() => {
    if (!version) return;
    const current = getValues("controls");
    const next = { ...current };
    for (const definition of version.definitions) {
      next[definition.id] ??= { applicable: true, na_reason: "" };
    }
    if (Object.keys(next).length !== Object.keys(current).length) setValue("controls", next);
  }, [version, getValues, setValue]);

  const notApplicable = version
    ? version.definitions.filter((d) => controls[d.id]?.applicable === false).length
    : 0;

  return (
    <div className="space-y-6">
      <StepHeading title="Catalogo e applicabilità">
        Scegli la versione del catalogo e indica i controlli che non si applicano a questo progetto.
        Un controllo non applicabile richiede sempre una motivazione (regola R7).
      </StepHeading>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <Field
          label="Versione del catalogo"
          help="Il progetto resta sulla versione con cui nasce (regola R6): il catalogo pubblicato è immutabile."
          className="w-56"
        >
          {(a11y) => (
            <Controller
              control={control}
              name="catalog_version"
              render={({ field }) => (
                <Select
                  {...a11y}
                  className="w-full"
                  value={field.value}
                  onChange={(event) => {
                    field.onChange(event.target.value);
                    setValue("controls", {});
                  }}
                >
                  {(versions.data ?? []).map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.code}
                    </option>
                  ))}
                </Select>
              )}
            />
          )}
        </Field>
        <p className="text-sm text-muted-foreground" aria-live="polite">
          {version
            ? `${version.definitions.length - notApplicable} applicabili · ${notApplicable} non applicabili`
            : ""}
        </p>
      </div>

      <ul
        className="divide-y divide-border rounded-xl border border-border"
        aria-label="Controlli del catalogo"
      >
        {(version?.definitions ?? []).map((definition) => {
          const choice = controls[definition.id];
          const applicable = choice?.applicable !== false;
          return (
            <li key={definition.id} className={cn("p-4", !applicable && "bg-muted/40")}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-sm font-semibold">{definition.code}</span>
                    <StatusBadge status={definition.priority} />
                    <span className="text-xs text-muted-foreground">
                      {SCOPE_LABEL[definition.scope] ?? definition.scope} ·{" "}
                      {definition.procedure_ref}
                    </span>
                  </div>
                  <p className="mt-1 text-sm">{definition.title}</p>
                  <details className="mt-1 text-xs text-muted-foreground">
                    <summary className="w-fit cursor-pointer select-none hover:text-foreground">
                      Testo integrale
                    </summary>
                    <p className="mt-1 max-w-3xl leading-5">{definition.full_text}</p>
                  </details>
                </div>
                <label className="flex shrink-0 cursor-pointer items-center gap-2 text-sm">
                  <Input
                    type="checkbox"
                    aria-label={`${definition.code} applicabile`}
                    checked={applicable}
                    onChange={(event) =>
                      setValue(
                        `controls.${definition.id}`,
                        { applicable: event.target.checked, na_reason: "" },
                        { shouldDirty: true },
                      )
                    }
                  />
                  Applicabile
                </label>
              </div>
              {!applicable && (
                <div className="mt-3">
                  <Field label={`Motivo della non applicabilità di ${definition.code}`} required>
                    <Textarea
                      rows={2}
                      className="w-full"
                      placeholder="Perché questo controllo non si applica al progetto?"
                      {...register(`controls.${definition.id}.na_reason`)}
                    />
                  </Field>
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
