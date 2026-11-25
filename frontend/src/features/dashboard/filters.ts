/** Filtri del cruscotto: vivono nell'URL (condivisibili) e coincidono con i parametri dell'API. */

export interface DashboardFilters {
  preset: string; // 30 | 90 | 365 | ytd | custom
  from: string;
  asOf: string;
  office: string[];
  architect: string[];
  status: string[];
  scope: string[];
  priority: string[];
}

export const DEFAULT_PRESET = "365";
export const PRESETS: { value: string; label: string }[] = [
  { value: "30", label: "Ultimi 30 giorni" },
  { value: "90", label: "Ultimi 90 giorni" },
  { value: "365", label: "Ultimi 365 giorni" },
  { value: "ytd", label: "Anno corrente" },
  { value: "custom", label: "Personalizzato" },
];

const LISTS = ["office", "architect", "status", "scope", "priority"] as const;

export function filtersFromSearch(params: URLSearchParams): DashboardFilters {
  const list = (key: string) => (params.get(key) ?? "").split(",").filter(Boolean);
  const from = params.get("from") ?? "";
  const preset = params.get("preset") ?? (from ? "custom" : DEFAULT_PRESET);
  return {
    preset: PRESETS.some((p) => p.value === preset) ? preset : DEFAULT_PRESET,
    from,
    asOf: params.get("as_of") ?? "",
    office: list("office"),
    architect: list("architect"),
    status: list("status"),
    scope: list("scope"),
    priority: list("priority"),
  };
}

/** Parametri URL/API: solo ciò che differisce dal default, così gli indirizzi restano corti. */
export function filtersToSearch(f: DashboardFilters): URLSearchParams {
  const params = new URLSearchParams();
  if (f.preset !== DEFAULT_PRESET) params.set("preset", f.preset);
  if (f.preset === "custom" && f.from) params.set("from", f.from);
  if (f.asOf) params.set("as_of", f.asOf);
  for (const key of LISTS) {
    if (f[key].length) params.set(key, f[key].join(","));
  }
  return params;
}

export function isFiltered(f: DashboardFilters): boolean {
  return filtersToSearch(f).size > 0;
}
