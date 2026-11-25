import { RotateCcw } from "lucide-react";
import { useId } from "react";

import { Button, Input, Select } from "@/components/Controls";
import { SearchSelect } from "@/components/SearchSelect";
import { todayIso } from "@/lib/dates";

import { isFiltered, PRESETS, type DashboardFilters } from "./filters";
import type { Dashboard } from "./types";

type ListKey = "office" | "architect" | "status" | "scope" | "priority";

function Multi({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: { id: string | number; name: string }[];
  value: string[];
  onChange: (value: string[]) => void;
}) {
  const id = useId();
  return (
    <div className="min-w-44 flex-1 space-y-1">
      <label htmlFor={id} className="text-xs font-medium text-muted-foreground">
        {label}
      </label>
      <SearchSelect
        multiple
        id={id}
        options={options.map((o) => ({ value: String(o.id), label: o.name }))}
        value={value}
        onChange={onChange}
        placeholder="Tutti"
      />
    </div>
  );
}

/** Filtri globali (Periodo, Ufficio, Architetto, Stato, Ambito, Priorità): stato nell'URL. */
export function FiltersBar({
  filters,
  options,
  onChange,
}: {
  filters: DashboardFilters;
  options: Dashboard["options"] | undefined;
  onChange: (next: DashboardFilters) => void;
}) {
  const set = <K extends keyof DashboardFilters>(key: K, value: DashboardFilters[K]) =>
    onChange({ ...filters, [key]: value });
  const list = (key: ListKey) => (value: string[]) => set(key, value);
  return (
    <div
      role="group"
      aria-label="Filtri globali"
      className="space-y-3 rounded-xl border border-border bg-card p-4"
    >
      <div className="flex flex-wrap items-end gap-4">
        <label className="space-y-1 text-xs font-medium text-muted-foreground">
          Periodo
          <Select
            className="block w-48 text-sm text-foreground"
            value={filters.preset}
            onChange={(e) => set("preset", e.target.value)}
          >
            {PRESETS.map((p) => (
              <option key={p.value} value={p.value}>
                {p.label}
              </option>
            ))}
          </Select>
        </label>
        {filters.preset === "custom" && (
          <label className="space-y-1 text-xs font-medium text-muted-foreground">
            Dal
            <Input
              type="date"
              className="block text-sm text-foreground"
              max={filters.asOf || todayIso()}
              value={filters.from}
              onChange={(e) => set("from", e.target.value)}
            />
          </label>
        )}
        <label className="space-y-1 text-xs font-medium text-muted-foreground">
          Al (data di riferimento)
          <Input
            type="date"
            className="block text-sm text-foreground"
            max={todayIso()}
            value={filters.asOf}
            onChange={(e) => set("asOf", e.target.value)}
          />
        </label>
        <Multi
          label="Ufficio Change"
          options={options?.offices ?? []}
          value={filters.office}
          onChange={list("office")}
        />
        <Multi
          label="Architetto"
          options={options?.architects ?? []}
          value={filters.architect}
          onChange={list("architect")}
        />
      </div>
      <div className="flex flex-wrap items-end gap-4">
        <Multi
          label="Stato progetto"
          options={options?.statuses ?? []}
          value={filters.status}
          onChange={list("status")}
        />
        <Multi
          label="Ambito"
          options={options?.scopes ?? []}
          value={filters.scope}
          onChange={list("scope")}
        />
        <Multi
          label="Priorità"
          options={options?.priorities ?? []}
          value={filters.priority}
          onChange={list("priority")}
        />
        <Button
          type="button"
          variant="secondary"
          disabled={!isFiltered(filters)}
          onClick={() =>
            onChange({
              preset: "365",
              from: "",
              asOf: "",
              office: [],
              architect: [],
              status: [],
              scope: [],
              priority: [],
            })
          }
        >
          <RotateCcw className="size-4" aria-hidden /> Azzera filtri
        </Button>
      </div>
      <p className="text-xs text-muted-foreground">
        Ambito e Priorità restringono il calcolo (IAA ristretto ai controlli scelti). Senza il
        filtro Stato il perimetro è: attivi, in chiusura e sospesi.
      </p>
    </div>
  );
}
