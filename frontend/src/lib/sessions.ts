/** Esiti, priorità e stati di verifica: etichette, toni e anteprima dell'IAA di una bozza. */

import { Check, CircleAlert, Minus, X, type LucideIcon } from "lucide-react";

export type Outcome = "CONFORME" | "NON_CONFORME" | "DA_REVISIONARE" | "NON_APPLICABILE";
export type Tone = "ok" | "danger" | "warn" | "muted";

export interface OutcomeMeta {
  label: string;
  short: string;
  icon: LucideIcon;
  tone: Tone;
}

/** Colore + icona + testo: l'esito non è mai affidato al solo colore (daltonici). */
export const OUTCOME_META: Record<Outcome, OutcomeMeta> = {
  CONFORME: { label: "Conforme", short: "C", icon: Check, tone: "ok" },
  NON_CONFORME: { label: "Non conforme", short: "NC", icon: X, tone: "danger" },
  DA_REVISIONARE: { label: "Da revisionare", short: "DR", icon: CircleAlert, tone: "warn" },
  NON_APPLICABILE: { label: "Non applicabile", short: "NA", icon: Minus, tone: "muted" },
};

export const OUTCOMES = Object.keys(OUTCOME_META) as Outcome[];

export const TONE_CLASSES: Record<Tone, string> = {
  ok: "border-ok/30 bg-ok-subtle text-ok",
  danger: "border-danger/30 bg-danger-subtle text-danger",
  warn: "border-warn/30 bg-warn-subtle text-warn",
  muted: "border-border bg-muted text-muted-foreground",
};

export const SCOPE_LABEL: Record<string, string> = {
  ADERENZA: "Aderenza architetturale",
  DOCUMENTALE: "Documentale",
  PRESIDIO: "Presidio",
  RESILIENZA: "Resilienza",
};

export const PROJECT_TYPE_LABEL: Record<string, string> = {
  BUSINESS: "Business",
  ITxIT: "IT x IT",
};

export type NextVerificationState = "OK" | "SCADUTA" | "MANCANTE" | "NON_RICHIESTA";

export const NEXT_VERIFICATION_META: Record<
  NextVerificationState,
  { label: string; tone: Tone; help: string }
> = {
  OK: {
    label: "Prossima verifica",
    tone: "ok",
    help: "Esiste una verifica pianificata nel futuro (regola R3).",
  },
  SCADUTA: {
    label: "Verifica scaduta",
    tone: "danger",
    help: "La verifica pianificata è già passata e non è stata eseguita: riprogrammala o eseguila (R3).",
  },
  MANCANTE: {
    label: "Senza prossima verifica",
    tone: "danger",
    help: "Un progetto attivo deve sempre avere una prossima verifica (R3): pianificala dalla tab Sessioni.",
  },
  NON_RICHIESTA: {
    label: "Verifica non richiesta",
    tone: "muted",
    help: "La prossima verifica è obbligatoria solo per i progetti attivi.",
  },
};

/**
 * Anteprima dell'IAA mentre si compila una bozza: Conforme / (esiti − Non applicabili).
 * Solo conteggi interi, nessun importo: il valore ufficiale resta quello calcolato dal backend
 * (`domain/kpi.py`) e mostrato a sessione salvata.
 */
export function liveIaa(outcomes: readonly Outcome[]): number | null {
  const applicable = outcomes.filter((outcome) => outcome !== "NON_APPLICABILE").length;
  if (applicable === 0) return null;
  const conforming = outcomes.filter((outcome) => outcome === "CONFORME").length;
  return (conforming / applicable) * 100;
}

export function countByOutcome(outcomes: readonly Outcome[]): Record<Outcome, number> {
  const counts: Record<Outcome, number> = {
    CONFORME: 0,
    NON_CONFORME: 0,
    DA_REVISIONARE: 0,
    NON_APPLICABILE: 0,
  };
  for (const outcome of outcomes) counts[outcome] += 1;
  return counts;
}

/** R2 lato client (solo per la marcatura immediata): «cambiato» = esiste una base e differisce. */
export function isChanged(previous: Outcome | null, current: Outcome): boolean {
  return previous !== null && previous !== current;
}
