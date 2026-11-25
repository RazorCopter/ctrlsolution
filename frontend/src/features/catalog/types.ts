export interface CatalogDefinition {
  id: string;
  code: string;
  title: string;
  full_text: string;
  scope: string;
  priority: string;
  procedure_ref: string;
  evidence_required: boolean;
  guidance: string;
  sort_order: number;
}

export interface CatalogVersion {
  id: string;
  code: string;
  status: "DRAFT" | "PUBLISHED" | "RETIRED";
  published_at: string | null;
  published_by_name: string | null;
  changelog: string;
  projects_count: number;
  definitions: CatalogDefinition[];
}

export interface CatalogDiff {
  against: string | null;
  added: { code: string; title: string }[];
  removed: { code: string; title: string }[];
  changed: {
    code: string;
    fields: string[];
    before: Record<string, unknown>;
    after: Record<string, unknown>;
  }[];
  total: number;
}

export const FIELD_LABEL: Record<string, string> = {
  title: "titolo",
  full_text: "testo integrale",
  scope: "ambito",
  priority: "priorità",
  procedure_ref: "procedura",
  evidence_required: "evidenza richiesta",
  guidance: "guida",
};
