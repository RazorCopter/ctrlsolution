/**
 * Date di calendario (senza orario) come stringhe ISO `AAAA-MM-GG`, il formato dell'API.
 * Si lavora sempre sul calendario locale: `new Date("2026-11-25")` sarebbe UTC e nei fusi
 * a ovest di Greenwich cadrebbe il giorno prima.
 */

const MS_PER_DAY = 86_400_000;

const dateFormatter = new Intl.DateTimeFormat("it-IT", {
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
});

export function parseIsoDate(iso: string): Date {
  const [year, month, day] = iso.split("-").map(Number);
  return new Date(year ?? 1970, (month ?? 1) - 1, day ?? 1);
}

export function toIsoDate(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

export function todayIso(): string {
  return toIsoDate(new Date());
}

export function addDaysIso(iso: string, days: number): string {
  const date = parseIsoDate(iso);
  date.setDate(date.getDate() + days);
  return toIsoDate(date);
}

/** Giorni di calendario da oggi (negativo se passata). */
export function daysFromToday(iso: string): number {
  const target = parseIsoDate(iso).getTime();
  const today = parseIsoDate(todayIso()).getTime();
  return Math.round((target - today) / MS_PER_DAY);
}

/** `2026-11-25` -> `25/11/2026`; assente -> trattino. */
export function formatDate(iso: string | null | undefined): string {
  return iso ? dateFormatter.format(parseIsoDate(iso)) : "–";
}

export function relativeDays(iso: string): string {
  const days = daysFromToday(iso);
  if (days === 0) return "oggi";
  if (days === 1) return "domani";
  if (days === -1) return "ieri";
  return days > 0 ? `tra ${days} giorni` : `${-days} giorni fa`;
}
