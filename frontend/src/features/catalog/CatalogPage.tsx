import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FilePlus2, Loader2, Lock, Pencil, Plus, Rocket, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";

import { Button, Select } from "@/components/Controls";
import { PageHeader } from "@/components/PageHeader";
import { StatusBadge } from "@/components/StatusBadge";
import { EmptyState, ErrorState, LoadingState } from "@/components/UiState";
import { useSession } from "@/features/auth/session";
import { errorMessage } from "@/features/projects/queries";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/dates";
import { canManageCatalog } from "@/lib/permissions";
import { SCOPE_LABEL } from "@/lib/sessions";

import { DefinitionDialog, NewDraftDialog, PublishDialog } from "./CatalogDialogs";
import { DiffPanel } from "./DiffPanel";
import type { CatalogDefinition, CatalogVersion } from "./types";

/** Catalogo controlli: versioni pubblicate (immutabili, R6) e editor della bozza. */
export function CatalogPage() {
  const { session } = useSession();
  const queryClient = useQueryClient();
  const manage = canManageCatalog(session);
  const versions = useQuery({
    queryKey: ["catalog-all"],
    queryFn: () => api.get<CatalogVersion[]>("/catalog/versions"),
  });
  const [selected, setSelected] = useState<string | null>(null);
  const [editing, setEditing] = useState<CatalogDefinition | "new" | null>(null);
  const [dialog, setDialog] = useState<"draft" | "publish" | null>(null);

  const current = versions.data?.find((v) => v.code === selected) ?? versions.data?.[0];
  const draft = versions.data?.find((v) => v.status === "DRAFT");
  const isDraft = current?.status === "DRAFT";
  useEffect(() => {
    if (selected && versions.data && !versions.data.some((v) => v.code === selected))
      setSelected(null);
  }, [selected, versions.data]);

  const refresh = () =>
    Promise.all(
      ["catalog-all", "catalog", "catalog-diff"].map((key) =>
        queryClient.invalidateQueries({ queryKey: [key] }),
      ),
    );

  const remove = useMutation({
    mutationFn: (definition: CatalogDefinition) =>
      api.delete(`/catalog/definitions/${definition.id}`),
    onSuccess: refresh,
  });
  const discard = useMutation({
    mutationFn: (version: CatalogVersion) => api.delete(`/catalog/versions/${version.id}`),
    onSuccess: async () => {
      setSelected(null);
      await refresh();
    },
  });
  const retire = useMutation({
    mutationFn: (version: CatalogVersion) => api.post(`/catalog/versions/${version.id}/retire`),
    onSuccess: refresh,
  });

  return (
    <section className="space-y-6">
      <PageHeader
        eyebrow="Configurazione"
        title="Catalogo controlli"
        description="Le versioni pubblicate sono immutabili (regola R6): per cambiare un controllo si apre una bozza e si pubblica una nuova versione. I progetti restano sulla versione con cui sono nati."
        actions={
          versions.data && (
            <>
              <label className="flex min-w-0 items-center gap-2 text-sm text-muted-foreground">
                Versione
                <Select
                  aria-label="Versione del catalogo"
                  value={current?.code ?? ""}
                  onChange={(event) => setSelected(event.target.value)}
                >
                  {versions.data.map((v) => (
                    <option key={v.id} value={v.code}>
                      {v.code}
                      {v.status === "DRAFT"
                        ? " (bozza)"
                        : v.status === "RETIRED"
                          ? " (ritirata)"
                          : ""}
                    </option>
                  ))}
                </Select>
              </label>
              {manage && !draft && (
                <Button type="button" variant="primary" onClick={() => setDialog("draft")}>
                  <FilePlus2 className="size-4" aria-hidden /> Nuova bozza
                </Button>
              )}
            </>
          )
        }
      />
      {versions.isLoading && <LoadingState />}
      {versions.isError && <ErrorState title="Impossibile caricare il catalogo" />}
      {current && (
        <>
          <div
            className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-xl border border-border bg-card p-5 text-sm"
            data-testid="catalog-summary"
          >
            <StatusBadge status={current.status} />
            <span className="font-medium">Versione {current.code}</span>
            <span className="text-muted-foreground">{current.definitions.length} controlli</span>
            {current.published_at && (
              <span className="text-muted-foreground">
                pubblicata il {formatDate(current.published_at.slice(0, 10))}
                {current.published_by_name ? ` da ${current.published_by_name}` : ""}
              </span>
            )}
            {current.status !== "DRAFT" && (
              <span className="text-muted-foreground">{current.projects_count} progetti</span>
            )}
            {current.changelog && (
              <span className="basis-full break-words text-muted-foreground">
                {current.changelog}
              </span>
            )}
            {!isDraft && (
              <span className="flex basis-full items-center gap-1.5 rounded-md bg-sunken px-2.5 py-1.5 text-xs text-muted-foreground">
                <Lock className="size-3.5 shrink-0" aria-hidden /> Versione non modificabile (R6).
              </span>
            )}
            {manage && isDraft && (
              <span className="ml-auto flex flex-wrap gap-2">
                <Button type="button" variant="secondary" onClick={() => setEditing("new")}>
                  <Plus className="size-4" aria-hidden /> Aggiungi controllo
                </Button>
                <Button
                  type="button"
                  variant="secondary"
                  disabled={discard.isPending}
                  onClick={() => discard.mutate(current)}
                >
                  <Trash2 className="size-4" aria-hidden /> Elimina bozza
                </Button>
                <Button type="button" variant="primary" onClick={() => setDialog("publish")}>
                  <Rocket className="size-4" aria-hidden /> Pubblica
                </Button>
              </span>
            )}
            {manage &&
              current.status === "PUBLISHED" &&
              versions.data &&
              versions.data.filter((v) => v.status === "PUBLISHED").length > 1 && (
                <Button
                  type="button"
                  variant="secondary"
                  className="ml-auto"
                  disabled={retire.isPending}
                  onClick={() => retire.mutate(current)}
                >
                  Ritira versione
                </Button>
              )}
          </div>
          {(remove.isError || discard.isError || retire.isError) && (
            <p
              role="alert"
              className="rounded-lg border border-danger/30 bg-danger-subtle p-3 text-sm text-danger"
            >
              {errorMessage(remove.error ?? discard.error ?? retire.error)}
            </p>
          )}

          <DiffPanel key={current.id} version={current} />

          {current.definitions.length === 0 ? (
            <EmptyState
              title="Nessun controllo in questa versione"
              detail={
                manage && isDraft ? "Usa «Aggiungi controllo» per popolare la bozza." : undefined
              }
            />
          ) : (
            <div
              className="overflow-auto rounded-xl border border-border bg-card"
              role="region"
              aria-label={`Controlli della versione ${current.code}`}
              tabIndex={0}
            >
              <table className="w-full min-w-[48rem] text-sm" data-testid="catalog-table">
                <thead className="bg-muted text-left text-xs uppercase tracking-wide text-muted-foreground">
                  <tr>
                    <th scope="col" className="px-3 py-2">
                      Codice
                    </th>
                    <th scope="col" className="px-3 py-2">
                      Ambito
                    </th>
                    <th scope="col" className="px-3 py-2">
                      Priorità
                    </th>
                    <th scope="col" className="px-3 py-2">
                      Procedura
                    </th>
                    <th scope="col" className="px-3 py-2">
                      Controllo
                    </th>
                    {manage && isDraft && (
                      <th scope="col" className="px-3 py-2">
                        <span className="sr-only">Azioni</span>
                      </th>
                    )}
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {current.definitions.map((d) => (
                    <tr key={d.id} data-testid={`def-${d.code}`} className="align-top">
                      <td className="whitespace-nowrap px-3 py-2.5 font-mono font-semibold">
                        {d.code}
                      </td>
                      <td className="px-3 py-2.5">{SCOPE_LABEL[d.scope] ?? d.scope}</td>
                      <td className="px-3 py-2.5">
                        <StatusBadge status={d.priority} />
                      </td>
                      <td className="whitespace-nowrap px-3 py-2.5">{d.procedure_ref || "–"}</td>
                      <td className="px-3 py-2.5">
                        <p className="break-words font-medium">{d.title}</p>
                        <details className="mt-1 text-xs text-muted-foreground">
                          <summary className="ease-out-soft w-fit cursor-pointer select-none rounded transition-colors duration-fast hover:text-foreground">
                            Testo integrale
                          </summary>
                          <p className="mt-1 max-w-3xl leading-5">{d.full_text}</p>
                          {d.guidance && (
                            <p className="mt-1 max-w-3xl leading-5">
                              <strong>Guida:</strong> {d.guidance}
                            </p>
                          )}
                        </details>
                      </td>
                      {manage && isDraft && (
                        <td className="whitespace-nowrap px-3 py-2.5 text-right">
                          <Button
                            type="button"
                            variant="secondary"
                            aria-label={`Modifica ${d.code}`}
                            onClick={() => setEditing(d)}
                          >
                            <Pencil className="size-4" aria-hidden />
                          </Button>{" "}
                          <Button
                            type="button"
                            variant="secondary"
                            aria-label={`Rimuovi ${d.code}`}
                            disabled={remove.isPending}
                            onClick={() => remove.mutate(d)}
                          >
                            {remove.isPending ? (
                              <Loader2 className="size-4 animate-spin" aria-hidden />
                            ) : (
                              <Trash2 className="size-4" aria-hidden />
                            )}
                          </Button>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}

      {dialog === "draft" && current && (
        <NewDraftDialog
          base={current}
          onClose={() => setDialog(null)}
          onDone={async (code) => {
            await refresh();
            setSelected(code);
            setDialog(null);
          }}
        />
      )}
      {dialog === "publish" && current && (
        <PublishDialog
          version={current}
          onClose={() => setDialog(null)}
          onDone={async () => {
            await refresh();
            setDialog(null);
          }}
        />
      )}
      {editing && current && (
        <DefinitionDialog
          version={current}
          definition={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onDone={async () => {
            await refresh();
            setEditing(null);
          }}
        />
      )}
    </section>
  );
}
