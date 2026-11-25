import { formatPercent } from "@/lib/format";

export const pct = (value: string | null | undefined, digits = 2) =>
  value === null || value === undefined ? "n.d." : formatPercent(value, digits);

/** Variazione in punti percentuali, con segno esplicito (il segno è informazione). */
export function formatPp(value: string | null | undefined): string {
  if (value === null || value === undefined) return "n.d.";
  const n = Number.parseFloat(value);
  const text = new Intl.NumberFormat("it-IT", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(Math.abs(n));
  return `${n > 0 ? "+" : n < 0 ? "−" : ""}${text} pp`;
}
