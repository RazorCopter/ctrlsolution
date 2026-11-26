export type ReportKind = "portfolio" | "project";
export type ReportStatus = "READY" | "FAILED" | "NONE";

export interface ReportFileInfo {
  id: string;
  status: "READY" | "FAILED";
  pages: number | null;
  bytes: number | null;
  sha256: string | null;
  renderer: string;
  renderer_version: string;
  error: string | null;
  created_at: string;
  created_by: string | null;
}

export interface Report {
  id: string;
  kind: ReportKind;
  title: string;
  project: { id: string; code: string; name: string | null } | null;
  as_of: string;
  date_from: string;
  preset: string | null;
  generated_at: string;
  generated_by: { id: number | null; username: string; name: string };
  historical: boolean;
  options: { include_project_appendix?: boolean };
  schema_version: string;
  generator_version: string;
  payload_sha256: string;
  status: ReportStatus;
  latest_file: ReportFileInfo | null;
  ready_file: ReportFileInfo | null;
  files_count: number;
  can_download: boolean;
  pages: number | null;
  bytes: number | null;
  renderer: string | null;
  renderer_version: string | null;
  file_sha256: string | null;
}

export interface ReportDetail extends Report {
  filters: Record<string, unknown>;
  kpi_params: Record<string, number>;
  catalog_versions: { code: string; status: string }[];
  files: ReportFileInfo[];
  payload_intact: boolean;
  ready_file_intact: boolean | null;
}

export interface ReportPage {
  results: Report[];
  next: string | null;
}

export interface ReportListFilters {
  kind: string;
  status: string;
  generatedFrom: string;
  generatedTo: string;
  mine: boolean;
}
