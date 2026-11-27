import type { ProjectDetail, ProjectRow } from "./types";

export type MissingFieldKey =
  | "change_office"
  | "pm"
  | "owner"
  | "type"
  | "golive_planned_date"
  | "next_verification";

export const MISSING_FIELD_LABEL: Record<MissingFieldKey, string> = {
  change_office: "Ufficio Change",
  pm: "Project Manager",
  owner: "Architetto responsabile",
  type: "Tipologia",
  golive_planned_date: "Data di go-live prevista",
  next_verification: "Prossima verifica pianificata",
};

/**
 * Calcola dinamicamente i campi obbligatori mancanti su un progetto aperto.
 * Restituisce un array vuoto per progetti chiusi, archiviati o già completi.
 */
export function missingProjectFields(project: ProjectDetail): MissingFieldKey[] {
  if (project.status === "CHIUSO" || project.archived) return [];
  const missing: MissingFieldKey[] = [];
  if (!project.change_office) missing.push("change_office");
  if (!project.pm) missing.push("pm");
  if (!project.owner) missing.push("owner");
  if (!project.type) missing.push("type");
  if (!project.golive_planned_date) missing.push("golive_planned_date");
  if (
    project.status === "ATTIVO" &&
    (project.next_verification.state === "MANCANTE" ||
      project.next_verification.state === "SCADUTA")
  ) {
    missing.push("next_verification");
  }
  return missing;
}

/** Variante per l'elenco `/progetti` (`ProjectRow` non espone `type`). */
export function missingProjectRowFields(project: ProjectRow): MissingFieldKey[] {
  if (project.status === "CHIUSO" || project.archived) return [];
  const missing: MissingFieldKey[] = [];
  if (!project.change_office) missing.push("change_office");
  if (!project.pm) missing.push("pm");
  if (!project.owner) missing.push("owner");
  if (!project.golive_planned_date) missing.push("golive_planned_date");
  if (
    project.status === "ATTIVO" &&
    (project.next_verification.state === "MANCANTE" ||
      project.next_verification.state === "SCADUTA")
  ) {
    missing.push("next_verification");
  }
  return missing;
}
