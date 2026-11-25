import { useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";

import { DataTable } from "@/components/DataTable";
import { PageHeader } from "@/components/PageHeader";
import { StatusBadge } from "@/components/StatusBadge";
import { ErrorState, LoadingState } from "@/components/UiState";
import { useList } from "@/lib/useList";

interface Definition {
  id: string;
  code: string;
  title: string;
  full_text: string;
  scope: string;
  priority: string;
  procedure_ref: string;
}
interface Version {
  id: string;
  code: string;
  status: string;
  changelog: string;
  definitions: Definition[];
}

const SCOPES: Record<string, string> = {
  ADERENZA: "Aderenza architetturale",
  DOCUMENTALE: "Documentale",
  PRESIDIO: "Presidio",
  RESILIENZA: "Resilienza",
};

const COLUMNS: ColumnDef<Definition>[] = [
  {
    accessorKey: "code",
    header: "Codice",
    cell: (c) => <span className="font-mono">{c.getValue<string>()}</span>,
  },
  {
    accessorKey: "scope",
    header: "Ambito",
    cell: (c) => SCOPES[c.getValue<string>()] ?? c.getValue<string>(),
  },
  {
    accessorKey: "priority",
    header: "Priorità",
    cell: (c) => <StatusBadge status={c.getValue<string>()} />,
  },
  { accessorKey: "title", header: "Controllo" },
  {
    accessorKey: "full_text",
    header: "Testo integrale",
    cell: (c) => <span className="block max-w-xl whitespace-normal">{c.getValue<string>()}</span>,
  },
];

export function CatalogPage() {
  const versions = useList<Version>("catalog", "/catalog/versions");
  const [selected, setSelected] = useState<string | null>(null);
  const current = versions.data?.find((v) => v.code === selected) ?? versions.data?.[0];
  return (
    <section className="space-y-6">
      <PageHeader
        eyebrow="Configurazione"
        title="Catalogo controlli"
        description="Versioni pubblicate: immutabili (regola R6). Editor bozza e pubblicazione arrivano con la milestone M2."
        actions={
          versions.data && (
            <label className="flex items-center gap-2 text-sm">
              Versione
              <select
                className="rounded-md border border-input bg-background px-2 py-1.5"
                value={current?.code ?? ""}
                onChange={(event) => setSelected(event.target.value)}
              >
                {versions.data.map((v) => (
                  <option key={v.id} value={v.code}>
                    {v.code}
                  </option>
                ))}
              </select>
            </label>
          )
        }
      />
      {versions.isLoading && <LoadingState />}
      {versions.isError && <ErrorState title="Impossibile caricare il catalogo" />}
      {current && (
        <>
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <StatusBadge status={current.status} /> {current.definitions.length} controlli ·{" "}
            {current.changelog}
          </p>
          <DataTable
            data={current.definitions}
            columns={COLUMNS}
            emptyLabel="Catalogo vuoto."
            rowHeight={56}
          />
        </>
      )}
    </section>
  );
}
