import type { NextVerificationState, Outcome } from "@/lib/sessions";

export interface NextVerification {
  date: string | null;
  state: NextVerificationState;
}

export interface ProjectRow {
  id: string;
  code: string;
  demand_id: string;
  name: string;
  status: string;
  change_office: string | null;
  change_office_name: string | null;
  pm: string | null;
  pm_name: string | null;
  owner: number | null;
  owner_name: string | null;
  catalog_version_code: string;
  legacy_sheet_name: string;
  managed_in_app: boolean;
  golive_planned_date: string | null;
  next_verification: NextVerification;
  last_verification_date: string | null;
  sessions_executed: number;
  archived: boolean;
  archived_at: string | null;
  archived_reason: string;
}

export interface ProjectControl {
  id: string;
  definition: string;
  code: string;
  title: string;
  full_text: string;
  scope: string;
  priority: string;
  procedure_ref: string;
  evidence_required: boolean;
  applicable: boolean;
  na_reason: string;
}

export interface ProjectLink {
  id?: string;
  kind: string;
  label: string;
  url: string;
}

export interface ProjectDetail extends ProjectRow {
  description: string;
  type: string;
  start_date: string | null;
  end_planned_date: string | null;
  catalog_version: string;
  co_architects: { id: number; name: string }[];
  suppliers: { id: string; name: string }[];
  links: ProjectLink[];
  controls: ProjectControl[];
  iaa: string | null;
  last_session: { id: string; seq: number; date: string } | null;
  can_edit: boolean;
  can_execute: boolean;
  can_delete: boolean;
  delete_blockers: string[];
  closure: {
    status: "RICHIESTA" | "APPROVATA" | "RESPINTA";
    outcome: ClosureOutcome;
    requested_at: string | null;
    approved_at: string | null;
  } | null;
  version: number;
}

export type ClosureOutcome = "CERTIFICATO" | "CHIUSO_CON_DEBITI" | "CHIUSO_CON_DEROGA";

export interface ChecklistItem {
  key: string;
  label: string;
  ok: boolean;
  detail: string;
}

export interface ClosureChecklist {
  session: { id: string; seq: number; date: string } | null;
  items: ChecklistItem[];
  blocking: string[];
  proposed_outcome: ClosureOutcome | null;
  proposed_debts: { control: string; title: string }[];
  warnings: string[];
  can_close: boolean;
}

export interface ClosureState {
  project_status: string;
  checklist: ClosureChecklist | null;
  closure: {
    status: "RICHIESTA" | "APPROVATA" | "RESPINTA";
    outcome: ClosureOutcome;
    notes: string;
    decision_notes: string;
    requested_at: string | null;
    approved_at: string | null;
    requested_by: string | null;
    approved_by: string | null;
  } | null;
  can_request: boolean;
  can_decide: boolean;
  /** Chiusura diretta in un passo (v1.2): sostituisce il flusso richiesta/approvazione in UI. */
  can_close: boolean;
  /** Riapertura di un progetto CHIUSO, riservata all'Admin (`projects.reopen`). */
  can_reopen: boolean;
}

export type SessionStatus = "PIANIFICATA" | "ESEGUITA" | "ANNULLATA";

export interface SessionSummary {
  id: string;
  seq: number;
  status: SessionStatus;
  planned_date: string | null;
  executed_date: string | null;
  architect: number | null;
  architect_name: string | null;
  pm_name: string | null;
  change_office_name: string | null;
  next_verification_date: string | null;
  summary: string;
  copied_from_seq: number | null;
  counts: Record<Outcome, number>;
  changed_count: number;
  iaa: string | null;
  version: number;
}

export interface Evidence {
  id: string;
  kind: "LINK" | "FILE";
  title: string;
  url: string;
  file_name: string | null;
  download_url: string | null;
  uploaded_by_name: string | null;
  created_at: string;
}

export interface Assessment {
  id: string;
  code: string;
  title: string;
  full_text: string;
  scope: string;
  priority: string;
  evidence_required: boolean;
  applicable: boolean;
  outcome: Outcome;
  previous_outcome: Outcome | null;
  note: string;
  action_owner: string | null;
  action_owner_name: string | null;
  due_date: string | null;
  changed_vs_previous: boolean;
  evidences: Evidence[];
  debt: {
    id: string;
    external_id: string;
    status: string;
    due_date: string | null;
    owner_name: string | null;
  } | null;
  board: {
    id: string;
    status: string;
    reference: string;
    decision_date: string | null;
  } | null;
  version: number;
}

export interface SessionDetail extends SessionSummary {
  project: { id: string; code: string; name: string; status: string };
  assessments: Assessment[];
  can_execute: boolean;
  can_attach: boolean;
  evidence_removal: "none" | "free" | "reason";
  r4_gaps: { assessment: string; code: string; need: "board" | "debito" }[];
}

export interface MatrixCell {
  outcome: Outcome;
  note: string;
  changed: boolean;
}

export interface MatrixData {
  sessions: {
    id: string;
    seq: number;
    status: SessionStatus;
    date: string | null;
    iaa: string | null;
  }[];
  controls: {
    code: string;
    title: string;
    full_text: string;
    scope: string;
    priority: string;
    applicable: boolean;
    na_reason: string;
  }[];
  cells: Record<string, Record<string, MatrixCell>>;
}

export interface Office {
  id: string;
  name: string;
  kind: "INTERNO" | "FORNITORE";
  supplier_name: string | null;
  active: boolean;
}
export interface PersonRef {
  id: string;
  full_name: string;
  kind: string;
  active: boolean;
}
export interface SupplierRef {
  id: string;
  name: string;
  active: boolean;
}
export interface Architect {
  id: number;
  username: string;
  full_name: string;
}
export interface CatalogDefinition {
  id: string;
  code: string;
  title: string;
  full_text: string;
  scope: string;
  priority: string;
  procedure_ref: string;
  evidence_required: boolean;
  sort_order: number;
}
export interface CatalogVersionRef {
  id: string;
  code: string;
  status: string;
  definitions: CatalogDefinition[];
}
