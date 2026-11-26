import { useMutation } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import { useState } from "react";

import { Button, Input, Select, Textarea } from "@/components/Controls";
import { Field } from "@/components/Field";
import { Modal } from "@/components/Modal";
import { errorMessage } from "@/features/projects/queries";
import { api } from "@/lib/api";
import { SCOPE_LABEL } from "@/lib/sessions";

import type { CatalogDefinition, CatalogVersion } from "./types";

function nextCode(base: string): string {
  const [year, n] = base.split(".");
  return `${year}.${Number(n ?? 0) + 1}`;
}

/** Nuova bozza clonata dalla versione selezionata (R6: si modifica solo una bozza). */
export function NewDraftDialog({
  base,
  onClose,
  onDone,
}: {
  base: CatalogVersion;
  onClose: () => void;
  onDone: (code: string) => void | Promise<void>;
}) {
  const [code, setCode] = useState(nextCode(base.code));
  const [changelog, setChangelog] = useState("");
  const create = useMutation({
    mutationFn: () => api.post("/catalog/versions", { code, changelog, from_version: base.id }),
    onSuccess: () => onDone(code),
  });
  const valid = /^\d{4}\.\d{1,2}$/.test(code);
  return (
    <Modal
      open
      onOpenChange={(v) => !v && onClose()}
      title="Nuova bozza di catalogo"
      description={`La bozza parte da una copia della versione ${base.code}. Le versioni pubblicate non cambiano.`}
    >
      <div className="space-y-4">
        <Field
          label="Codice versione"
          required
          description="Formato AAAA.N, es. 2026.2"
          error={code && !valid ? "Formato non valido." : undefined}
        >
          <Input className="w-full" value={code} onChange={(e) => setCode(e.target.value)} />
        </Field>
        <Field label="Cosa cambia" description="Puoi completarlo anche alla pubblicazione.">
          <Textarea
            rows={3}
            className="w-full"
            value={changelog}
            onChange={(e) => setChangelog(e.target.value)}
          />
        </Field>
        {create.isError && (
          <p
            role="alert"
            className="rounded-lg border border-danger/30 bg-danger-subtle p-3 text-sm text-danger"
          >
            {errorMessage(create.error)}
          </p>
        )}
        <div className="flex justify-end gap-3">
          <Button type="button" variant="secondary" onClick={onClose}>
            Annulla
          </Button>
          <Button
            type="button"
            variant="primary"
            disabled={!valid || create.isPending}
            onClick={() => create.mutate()}
          >
            {create.isPending && <Loader2 className="size-4 animate-spin" aria-hidden />} Crea bozza
          </Button>
        </div>
      </div>
    </Modal>
  );
}

export function PublishDialog({
  version,
  onClose,
  onDone,
}: {
  version: CatalogVersion;
  onClose: () => void;
  onDone: () => void | Promise<void>;
}) {
  const [changelog, setChangelog] = useState(version.changelog);
  const publish = useMutation({
    mutationFn: () => api.post(`/catalog/versions/${version.id}/publish`, { changelog }),
    onSuccess: onDone,
  });
  return (
    <Modal
      open
      onOpenChange={(v) => !v && onClose()}
      title={`Pubblica la versione ${version.code}`}
      description="Dopo la pubblicazione la versione è immutabile (R6). I progetti esistenti restano sulla loro versione; i nuovi censimenti useranno questa."
    >
      <div className="space-y-4">
        <Field
          label="Changelog"
          required
          description="Cosa cambia rispetto alla versione precedente."
        >
          <Textarea
            rows={4}
            className="w-full"
            value={changelog}
            onChange={(e) => setChangelog(e.target.value)}
          />
        </Field>
        {publish.isError && (
          <p
            role="alert"
            className="rounded-lg border border-danger/30 bg-danger-subtle p-3 text-sm text-danger"
          >
            {errorMessage(publish.error)}
          </p>
        )}
        <div className="flex justify-end gap-3">
          <Button type="button" variant="secondary" onClick={onClose}>
            Annulla
          </Button>
          <Button
            type="button"
            variant="primary"
            disabled={!changelog.trim() || publish.isPending}
            onClick={() => publish.mutate()}
          >
            {publish.isPending && <Loader2 className="size-4 animate-spin" aria-hidden />} Pubblica
          </Button>
        </div>
      </div>
    </Modal>
  );
}

interface FormState {
  code: string;
  title: string;
  full_text: string;
  scope: string;
  priority: string;
  procedure_ref: string;
  evidence_required: boolean;
  guidance: string;
}

export function DefinitionDialog({
  version,
  definition,
  onClose,
  onDone,
}: {
  version: CatalogVersion;
  definition: CatalogDefinition | null;
  onClose: () => void;
  onDone: () => void | Promise<void>;
}) {
  const [form, setForm] = useState<FormState>({
    code: definition?.code ?? "",
    title: definition?.title ?? "",
    full_text: definition?.full_text ?? "",
    scope: definition?.scope ?? "ADERENZA",
    priority: definition?.priority ?? "NON_BLOCCANTE",
    procedure_ref: definition?.procedure_ref ?? "PIA 02.08",
    evidence_required: definition?.evidence_required ?? false,
    guidance: definition?.guidance ?? "",
  });
  const set = <K extends keyof FormState>(key: K, value: FormState[K]) =>
    setForm((f) => ({ ...f, [key]: value }));
  const save = useMutation({
    mutationFn: () =>
      definition
        ? api.patch(`/catalog/definitions/${definition.id}`, { ...form, code: undefined })
        : api.post("/catalog/definitions", { ...form, catalog_version: version.id }),
    onSuccess: onDone,
  });
  const codeOk = definition !== null || /^[A-Z]{2,4}-\d{2}$/.test(form.code);
  const valid = codeOk && form.title.trim() && form.full_text.trim();
  return (
    <Modal
      open
      wide
      onOpenChange={(v) => !v && onClose()}
      title={definition ? `Modifica ${definition.code}` : "Nuovo controllo"}
      description={`Bozza ${version.code}.`}
    >
      <div className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-3">
          <Field
            label="Codice"
            required
            description="Es. SEC-01"
            error={form.code && !codeOk ? "Formato AAA-NN." : undefined}
          >
            <Input
              className="w-full"
              value={form.code}
              disabled={definition !== null}
              onChange={(e) => set("code", e.target.value.toUpperCase())}
            />
          </Field>
          <Field label="Ambito">
            <Select
              className="w-full"
              value={form.scope}
              onChange={(e) => set("scope", e.target.value)}
            >
              {Object.entries(SCOPE_LABEL).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Priorità">
            <Select
              className="w-full"
              value={form.priority}
              onChange={(e) => set("priority", e.target.value)}
            >
              <option value="BLOCCANTE">Bloccante</option>
              <option value="NON_BLOCCANTE">Non bloccante</option>
            </Select>
          </Field>
        </div>
        <Field label="Titolo" required>
          <Input
            className="w-full"
            value={form.title}
            onChange={(e) => set("title", e.target.value)}
          />
        </Field>
        <Field label="Testo integrale" required>
          <Textarea
            rows={4}
            className="w-full"
            value={form.full_text}
            onChange={(e) => set("full_text", e.target.value)}
          />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Procedura di riferimento">
            <Input
              className="w-full"
              value={form.procedure_ref}
              onChange={(e) => set("procedure_ref", e.target.value)}
            />
          </Field>
          <label className="flex items-center gap-2 self-end rounded-md border border-input bg-sunken px-3 py-2 text-sm">
            <Input
              type="checkbox"
              checked={form.evidence_required}
              onChange={(e) => set("evidence_required", e.target.checked)}
            />
            Evidenza richiesta
          </label>
        </div>
        <Field label="Guida per l'architetto" description="Facoltativa.">
          <Textarea
            rows={2}
            className="w-full"
            value={form.guidance}
            onChange={(e) => set("guidance", e.target.value)}
          />
        </Field>
        {save.isError && (
          <p
            role="alert"
            className="rounded-lg border border-danger/30 bg-danger-subtle p-3 text-sm text-danger"
          >
            {errorMessage(save.error)}
          </p>
        )}
        <div className="flex justify-end gap-3">
          <Button type="button" variant="secondary" onClick={onClose}>
            Annulla
          </Button>
          <Button
            type="button"
            variant="primary"
            disabled={!valid || save.isPending}
            onClick={() => save.mutate()}
          >
            {save.isPending && <Loader2 className="size-4 animate-spin" aria-hidden />} Salva
            controllo
          </Button>
        </div>
      </div>
    </Modal>
  );
}
