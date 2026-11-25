import type { Assessment } from "./types";

/** Debito aperto con owner e scadenza (R4); un debito chiuso non conta. */
export function hasValidDebt(a: Assessment): boolean {
  return a.debt?.status === "APERTO" && Boolean(a.debt.owner_name) && Boolean(a.debt.due_date);
}

/** R4 lato interfaccia, per mostrare in anticipo ciò che il backend rifiuterà all'esecuzione. */
export function r4Missing(a: Assessment, outcome: string, due: string | null | undefined): boolean {
  if (outcome !== "NON_CONFORME") return false;
  return a.priority === "BLOCCANTE" ? !a.board : !(hasValidDebt(a) || due);
}
