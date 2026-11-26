import { type DashboardFilters, DEFAULT_PRESET } from "@/features/dashboard/filters";
import type { Tone } from "@/lib/sessions";
import { todayIso } from "@/lib/dates";

import type { Report } from "./types";

const dateTime = new Intl.DateTimeFormat("it-IT", {
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});

export function formatDateTime(iso: string | null | undefined): string {
  return iso ? dateTime.format(new Date(iso)) : "—";
}

const oneDecimal = new Intl.NumberFormat("it-IT", { maximumFractionDigits: 1 });

/** 512 -> "512 B", 48230 -> "47,1 KB", 2_400_000 -> "2,3 MB". */
export function formatBytes(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${oneDecimal.format(bytes / 1024)} KB`;
  return `${oneDecimal.format(bytes / (1024 * 1024))} MB`;
}

export function formatPages(pages: number | null | undefined): string {
  if (pages === null || pages === undefined) return "—";
  return pages === 1 ? "1 pagina" : `${pages} pagine`;
}

export const KIND_LABEL: Record<Report["kind"], string> = {
  portfolio: "Portafoglio",
  project: "Scheda progetto",
};

export interface StatusMeta {
  label: string;
  symbol: string;
  tone: Tone;
}

/** Testo + simbolo + colore: lo stato non è mai affidato al solo colore. */
export const STATUS_META: Record<Report["status"], StatusMeta> = {
  READY: { label: "Pronto", symbol: "✓", tone: "ok" },
  FAILED: { label: "Errore", symbol: "✕", tone: "danger" },
  NONE: { label: "Nessun PDF", symbol: "–", tone: "muted" },
};

/** `as_of` precedente a oggi: prossima verifica e Board riflettono lo stato alla generazione (IL-045). */
export function isHistorical(asOf: string | null | undefined, today: string = todayIso()): boolean {
  return Boolean(asOf) && (asOf as string) < today;
}

export const HISTORICAL_TITLE = "Report storico: prossima verifica e Board alla generazione";
export const HISTORICAL_TEXT =
  "La data di riferimento è precedente a oggi. Esiti, KPI, debiti e sessioni sono calcolati a quella data, ma la prossima verifica, le decisioni del Board e la checklist di chiusura riflettono lo stato disponibile al momento della generazione, non necessariamente quello storico.";

const LIST_KEYS = ["office", "architect", "status", "scope", "priority"] as const;

/**
 * Corpo di `POST /reports` per il portafoglio: ESATTAMENTE i filtri della dashboard
 * (stessi nomi dei parametri dell'API KPI), nessun valore calcolato nel client.
 */
export function buildPortfolioRequest(
  filters: DashboardFilters,
  includeProjectAppendix: boolean,
): Record<string, unknown> {
  const body: Record<string, unknown> = {
    kind: "portfolio",
    preset: filters.preset || DEFAULT_PRESET,
    include_project_appendix: includeProjectAppendix,
  };
  if (filters.asOf) body.as_of = filters.asOf;
  if (filters.preset === "custom" && filters.from) body.from = filters.from;
  for (const key of LIST_KEYS) {
    if (filters[key].length) body[key] = [...filters[key]];
  }
  return body;
}

export function buildProjectRequest(projectId: string, asOf?: string): Record<string, unknown> {
  return { kind: "project", project_id: projectId, ...(asOf ? { as_of: asOf } : {}) };
}

interface OptionsLike {
  offices?: { id: string | number; name: string }[];
  architects?: { id: string | number; name: string }[];
  statuses?: { id: string | number; name: string }[];
  scopes?: { id: string | number; name: string }[];
  priorities?: { id: string | number; name: string }[];
}

const FILTER_LABEL: Record<(typeof LIST_KEYS)[number], string> = {
  office: "Ufficio",
  architect: "Architetto",
  status: "Stato",
  scope: "Ambito",
  priority: "Priorità",
};
const OPTION_KEY: Record<(typeof LIST_KEYS)[number], keyof OptionsLike> = {
  office: "offices",
  architect: "architects",
  status: "statuses",
  scope: "scopes",
  priority: "priorities",
};

/** Filtri attivi in forma leggibile (nome al posto dell'id quando le opzioni sono note). */
export function describeFilters(
  filters: DashboardFilters,
  options: OptionsLike | undefined,
): { label: string; value: string }[] {
  const out: { label: string; value: string }[] = [];
  for (const key of LIST_KEYS) {
    if (!filters[key].length) continue;
    const known = options?.[OPTION_KEY[key]] ?? [];
    const names = filters[key].map((id) => known.find((o) => String(o.id) === id)?.name ?? id);
    out.push({ label: FILTER_LABEL[key], value: names.join(", ") });
  }
  return out;
}

/** Messaggio in italiano per un report il cui ultimo rendering è fallito. */
export function failureMessage(error: string | null | undefined): string {
  return error
    ? `Il PDF non è stato generato (${error}). Lo snapshot dei dati è stato conservato: riprovando il rendering il contenuto resta quello congelato.`
    : "Il PDF non è stato generato. Lo snapshot dei dati è stato conservato: riprovando il rendering il contenuto resta quello congelato.";
}
