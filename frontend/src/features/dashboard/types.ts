import type { Outcome } from "@/lib/sessions";

/** Risposta di `GET /kpi/dashboard`: indici già in percentuale (stringhe), nessun calcolo nel client. */
export type Readiness = "ROSSO" | "ARANCIONE" | "VERDE";

export interface RankingRow {
  id: string;
  code: string;
  name: string;
  status: string;
  office: string;
  architect: string;
  pm: string;
  golive: string | null;
  readiness: { state: Readiness; reasons: string[]; golive_missing: boolean };
  ricicli: number;
  last_date: string | null;
  next_date: string | null;
  next_state: string;
  iaa: string | null;
  iaa_weighted: string | null;
  completeness: string | null;
  blocking_open: number;
  blocking_non_conformi: number;
}

export interface TrendPoint {
  date: string;
  projects: number;
  iaa: string | null;
  scopes: Record<string, string | null>;
}

export interface Group {
  id: string;
  name: string;
  projects: number;
  iaa: string | null;
}

export interface CriticalControl {
  code: string;
  title: string;
  priority: string;
  scope: string;
  applicable: number;
  critical: number;
  non_conformi: number;
  da_revisionare: number;
  not_applicable: number;
  projects: number;
  critical_pct: string | null;
}

export interface AgingEpisode {
  project: string;
  control: string;
  start: string;
  days: number;
}

export interface Option {
  id: string | number;
  name: string;
}

export interface Dashboard {
  as_of: string;
  from: string;
  cards: {
    iaa_banca: {
      value: string | null;
      pooled: string | null;
      delta_pp: string | null;
      projects_with_iaa: number;
    };
    iaa_weighted_banca: string | null;
    completeness_banca: string | null;
    projects: { total: number; without_sessions: number };
    blocking: { total: number; non_conformi: number; da_revisionare: number; projects: number };
    at_risk: {
      red: number;
      orange: number;
      green: number;
      without_golive: number;
      projects: number;
    };
    debts: { open: number; overdue: number };
    coverage: {
      covered: number;
      total: number;
      pct: string | null;
      without_next_verification: string[];
    };
  };
  trend: TrendPoint[];
  by_office: Group[];
  by_architect: Group[];
  by_scope: Record<string, string | null>;
  ranking: RankingRow[];
  critical_controls: CriticalControl[];
  blocking_detail: {
    project_id: string;
    project: string;
    name: string;
    code: string;
    outcome: Outcome;
  }[];
  heatmap: {
    projects: string[];
    controls: string[];
    cells: Record<string, Record<string, Outcome>>;
    sessions: Record<string, string>;
    project_ids: Record<string, string>;
    titles: Record<string, string>;
  };
  aging: {
    episodes: number;
    open: number;
    closed: number;
    mean_days: string | null;
    median_days: string | null;
    open_list: AgingEpisode[];
  };
  effort: { id: string | null; name: string; sessions: number; projects: number; owned: number }[];
  debts_board: {
    open: number;
    overdue: number;
    created: number;
    closed: number;
    board: { IN_ATTESA: number; APPROVATA_DEROGA: number; RESPINTA: number };
  };
  applied: {
    preset: string;
    statuses: string[];
    weight_blocking: number;
    weight_non_blocking: number;
    readiness_days: number;
    coverage_days: number;
  };
  options: {
    offices: Option[];
    architects: Option[];
    statuses: Option[];
    scopes: Option[];
    priorities: Option[];
  };
}

export interface KpiSettings {
  weight_blocking: number;
  weight_non_blocking: number;
  readiness_days: number;
  coverage_days: number;
  version: number;
  updated_at: string;
  updated_by: string | null;
}
