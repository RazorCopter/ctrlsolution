import { ChevronDown, RotateCcw, SlidersHorizontal, X } from "lucide-react";
import { useId, useMemo, useState } from "react";

import { Button, Input, Select } from "@/components/Controls";
import { SearchSelect } from "@/components/SearchSelect";
import { todayIso } from "@/lib/dates";
import { cn } from "@/lib/utils";

import { isFiltered, PRESETS, type DashboardFilters } from "./filters";
import type { Dashboard } from "./types";

type ListKey = "office" | "architect" | "status" | "scope" | "priority";

const EMPTY: DashboardFilters = {
  preset: "365",
  from: "",
  asOf: "",
  office: [],
  architect: [],
  status: [],
  scope: [],
  priority: [],
};

const SECONDARY: { key: ListKey; label: string; options: keyof Dashboard["options"] }[] = [
  { key: "office", label: "Ufficio Change", options: "offices" },
  { key: "architect", label: "Architetto", options: "architects" },
  { key: "status", label: "Stato progetto", options: "statuses" },
  { key: "scope", label: "Ambito", options: "scopes" },
  { key: "priority", label: "Priorità", options: "priorities" },
];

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

/** Chip di un filtro attivo: si legge e si rimuove senza aprire il pannello. */
function ActiveChip({ label, onRemove }: { label: string; onRemove: () => void }) {
  return (
    <span className="inline-flex max-w-[16rem] items-center gap-1 rounded-full border border-accent/40 bg-accent-subtle py-0.5 pl-2.5 pr-1 text-xs font-medium text-accent">
      <span className="truncate">{label}</span>
      <button
        type="button"
        onClick={onRemove}
        aria-label={`Rimuovi il filtro ${label}`}
        className="rounded-full p-0.5 transition-colors duration-fast hover:bg-accent/20"
      >
        <X className="size-3" aria-hidden />
      </button>
    </span>
  );
}

/**
 * Filtri globali del cruscotto. Lo stato resta nell'URL (indirizzi condivisibili) e la semantica
 * è quella di `filters.ts`: qui cambia solo la presentazione.
 *
 * Periodo e data di riferimento sono sempre visibili perché determinano la lettura di ogni
 * numero; i cinque filtri di perimetro stanno in «Altri filtri», ma **ogni filtro attivo resta
 * visibile come chip** anche a pannello chiuso: nessun filtro può passare inosservato.
 */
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

  const activeCount = SECONDARY.reduce((sum, { key }) => sum + filters[key].length, 0);
  // Chiuso anche quando ci sono filtri attivi: i chip qui sotto li mostrano già per nome, e
  // aprire il pannello da solo spingerebbe i KPI sotto la piega — il difetto che si voleva
  // risolvere. Il contatore sul pulsante dice quanti sono.
  const [open, setOpen] = useState(false);
  const panelId = useId();

  /** Etichette leggibili dei filtri attivi (gli id da soli non dicono nulla). */
  const chips = useMemo(
    () =>
      SECONDARY.flatMap(({ key, label, options: optionsKey }) =>
        filters[key].map((id) => {
          const name = options?.[optionsKey]?.find((o) => String(o.id) === id)?.name ?? id;
          return {
            id: `${key}:${id}`,
            label: `${label}: ${name}`,
            remove: () =>
              set(
                key,
                filters[key].filter((v) => v !== id),
              ),
          };
        }),
      ),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [filters, options],
  );

  return (
    <div
      role="group"
      aria-label="Filtri globali"
      className="rounded-xl border border-border bg-card"
    >
      <div className="flex flex-wrap items-end gap-x-4 gap-y-3 p-3">
        <label className="space-y-1 text-xs font-medium text-muted-foreground">
          Periodo
          <Select
            className="block w-44 text-sm text-foreground"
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

        <div className="ml-auto flex items-center gap-2">
          <Button
            type="button"
            variant="secondary"
            aria-expanded={open}
            aria-controls={panelId}
            onClick={() => setOpen((v) => !v)}
          >
            <SlidersHorizontal className="size-4" aria-hidden />
            Altri filtri
            {activeCount > 0 && (
              <span className="rounded-full bg-accent px-1.5 text-2xs font-semibold tabular-nums text-accent-foreground">
                {activeCount}
              </span>
            )}
            <ChevronDown
              className={cn(
                "ease-out-soft size-4 transition-transform duration-fast",
                open && "rotate-180",
              )}
              aria-hidden
            />
          </Button>
          <Button
            type="button"
            variant="secondary"
            disabled={!isFiltered(filters)}
            onClick={() => onChange(EMPTY)}
          >
            <RotateCcw className="size-4" aria-hidden /> Azzera filtri
          </Button>
        </div>
      </div>

      {chips.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 border-t border-border px-3 py-2">
          <span className="text-xs font-medium text-muted-foreground">Filtri attivi</span>
          {chips.map((chip) => (
            <ActiveChip key={chip.id} label={chip.label} onRemove={chip.remove} />
          ))}
        </div>
      )}

      {open && (
        <div
          id={panelId}
          className="animate-slide-up space-y-3 border-t border-border bg-sunken p-3"
        >
          <div className="flex flex-wrap items-end gap-4">
            {SECONDARY.map(({ key, label, options: optionsKey }) => (
              <Multi
                key={key}
                label={label}
                options={options?.[optionsKey] ?? []}
                value={filters[key]}
                onChange={list(key)}
              />
            ))}
          </div>
          <p className="text-xs leading-relaxed text-muted-foreground">
            Ambito e Priorità restringono il calcolo (IAA ristretto ai controlli scelti). Senza il
            filtro Stato il perimetro è: attivi, in chiusura e sospesi.
          </p>
        </div>
      )}
    </div>
  );
}
