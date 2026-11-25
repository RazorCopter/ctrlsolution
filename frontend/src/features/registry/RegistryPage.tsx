import { useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";

import { DataTable } from "@/components/DataTable";
import { PageHeader } from "@/components/PageHeader";
import { ErrorState, LoadingState } from "@/components/UiState";
import { useList } from "@/lib/useList";

interface Office {
  id: string;
  name: string;
  kind: string;
  supplier_name: string | null;
  active: boolean;
}
interface Supplier {
  id: string;
  name: string;
  active: boolean;
}
interface Person {
  id: string;
  full_name: string;
  kind: string;
  email: string;
  active: boolean;
}

const yesNo = (value: boolean) => (value ? "Sì" : "No");

const OFFICE_COLUMNS: ColumnDef<Office>[] = [
  { accessorKey: "name", header: "Ufficio Change" },
  { accessorKey: "kind", header: "Tipo" },
  {
    accessorKey: "supplier_name",
    header: "Fornitore",
    cell: (c) => c.getValue<string | null>() ?? "-",
  },
  { accessorKey: "active", header: "Attivo", cell: (c) => yesNo(c.getValue<boolean>()) },
];
const SUPPLIER_COLUMNS: ColumnDef<Supplier>[] = [
  { accessorKey: "name", header: "Fornitore" },
  { accessorKey: "active", header: "Attivo", cell: (c) => yesNo(c.getValue<boolean>()) },
];
const PERSON_COLUMNS: ColumnDef<Person>[] = [
  { accessorKey: "full_name", header: "Nome" },
  { accessorKey: "kind", header: "Ruolo" },
  { accessorKey: "email", header: "Email", cell: (c) => c.getValue<string>() || "-" },
  { accessorKey: "active", header: "Attivo", cell: (c) => yesNo(c.getValue<boolean>()) },
];

const TABS = [
  { id: "offices", label: "Uffici Change" },
  { id: "suppliers", label: "Fornitori" },
  { id: "persons", label: "Persone" },
] as const;

type TabId = (typeof TABS)[number]["id"];

export function RegistryPage() {
  const [tab, setTab] = useState<TabId>("offices");
  const offices = useList<Office>("offices", "/registry/offices", tab === "offices");
  const suppliers = useList<Supplier>("suppliers", "/registry/suppliers", tab === "suppliers");
  const persons = useList<Person>("persons", "/registry/persons", tab === "persons");
  const active = { offices, suppliers, persons }[tab];
  return (
    <section className="space-y-6">
      <PageHeader
        eyebrow="Configurazione"
        title="Anagrafiche"
        description="Uffici Change, fornitori e persone (PM/architetti). La modifica da interfaccia arriva con M2: le API di scrittura sono già attive per chi ha registry.manage."
      />
      <div role="tablist" aria-label="Anagrafiche" className="flex gap-1 border-b border-border">
        {TABS.map(({ id, label }) => (
          <button
            key={id}
            role="tab"
            type="button"
            aria-selected={tab === id}
            onClick={() => setTab(id)}
            className={`-mb-px border-b-2 px-4 py-2 text-sm ${tab === id ? "border-accent font-medium text-accent" : "border-transparent text-muted-foreground hover:text-foreground"}`}
          >
            {label}
          </button>
        ))}
      </div>
      {active.isLoading && <LoadingState />}
      {active.isError && <ErrorState title="Impossibile caricare l'anagrafica" />}
      {tab === "offices" && offices.data && (
        <DataTable
          data={offices.data}
          columns={OFFICE_COLUMNS}
          emptyLabel="Nessun ufficio."
          fitWidth
        />
      )}
      {tab === "suppliers" && suppliers.data && (
        <DataTable
          data={suppliers.data}
          columns={SUPPLIER_COLUMNS}
          emptyLabel="Nessun fornitore."
          fitWidth
        />
      )}
      {tab === "persons" && persons.data && (
        <DataTable
          data={persons.data}
          columns={PERSON_COLUMNS}
          emptyLabel="Nessuna persona."
          fitWidth
        />
      )}
    </section>
  );
}
