import { useMemo, useState, type KeyboardEvent } from "react";

import { formatDate, parseIsoDate } from "@/lib/dates";
import { SCOPE_LABEL } from "@/lib/sessions";
import { cn } from "@/lib/utils";

import type { TrendPoint } from "./types";
import { pct } from "./fmt";

const W = 760;
const H = 260;
const M = { top: 16, right: 24, bottom: 34, left: 48 };

interface Series {
  key: string;
  label: string;
  color: string;
  dash?: string;
  width: number;
  value: (p: TrendPoint) => string | null;
}

/**
 * L'IAA banca è la serie portante: accento, tratto pieno e più spesso. I quattro ambiti usano i
 * token `--chart-*` (palette fredda) perché ambra, rosso e verde restano riservati agli stati
 * operativi: un ambito colorato di giallo si leggerebbe come un allarme. La distinzione fra le
 * serie regge anche senza colore, grazie ai tratteggi.
 */
const SERIES: Series[] = [
  { key: "banca", label: "IAA banca", color: "hsl(var(--accent))", width: 3, value: (p) => p.iaa },
  {
    key: "ADERENZA",
    label: SCOPE_LABEL.ADERENZA ?? "Aderenza",
    color: "hsl(var(--chart-1))",
    dash: "6 4",
    width: 1.75,
    value: (p) => p.scopes.ADERENZA ?? null,
  },
  {
    key: "DOCUMENTALE",
    label: SCOPE_LABEL.DOCUMENTALE ?? "Documentale",
    color: "hsl(var(--chart-2))",
    dash: "2 3",
    width: 1.75,
    value: (p) => p.scopes.DOCUMENTALE ?? null,
  },
  {
    key: "PRESIDIO",
    label: SCOPE_LABEL.PRESIDIO ?? "Presidio",
    color: "hsl(var(--chart-3))",
    dash: "10 3 2 3",
    width: 1.75,
    value: (p) => p.scopes.PRESIDIO ?? null,
  },
  {
    key: "RESILIENZA",
    label: SCOPE_LABEL.RESILIENZA ?? "Resilienza",
    color: "hsl(var(--chart-4))",
    dash: "1 4",
    width: 1.75,
    value: (p) => p.scopes.RESILIENZA ?? null,
  },
];

const shortDate = (iso: string) => {
  const d = formatDate(iso);
  return `${d.slice(0, 6)}${d.slice(8)}`; // gg/mm/aa
};

const num = (v: string | null) => (v === null ? null : Number.parseFloat(v));

/**
 * Trend IAA as-of: banca + 4 ambiti. Il dettaglio di un punto sta in un pannello fisso sotto il
 * grafico (non in un tooltip che copre le linee); i punti si scorrono anche con le frecce e c'è
 * una tabella equivalente.
 */
export function TrendChart({ points: allPoints }: { points: TrendPoint[] }) {
  // i punti precedenti alla prima sessione non hanno dati: si parte dal primo con almeno un progetto avviato
  const firstWithData = allPoints.findIndex((p) => p.projects > 0);
  const points = firstWithData > 0 ? allPoints.slice(firstWithData) : allPoints;
  const [hidden, setHidden] = useState<Set<string>>(new Set());
  const [active, setActive] = useState<number | null>(null);
  const [table, setTable] = useState(false);
  const visible = SERIES.filter((s) => !hidden.has(s.key));

  const geometry = useMemo(() => {
    const times = points.map((p) => parseIsoDate(p.date).getTime());
    const t0 = Math.min(...times);
    const t1 = Math.max(...times);
    const values = points
      .flatMap((p) => visible.map((s) => num(s.value(p))))
      .filter((v): v is number => v !== null);
    const lo = values.length ? Math.max(0, Math.floor((Math.min(...values) - 5) / 10) * 10) : 0;
    const hi = values.length ? Math.min(100, Math.ceil((Math.max(...values) + 5) / 10) * 10) : 100;
    const x = (i: number) =>
      t1 === t0
        ? (M.left + W - M.right) / 2
        : M.left + (((times[i] ?? t0) - t0) / (t1 - t0)) * (W - M.left - M.right);
    const y = (v: number) => M.top + (1 - (v - lo) / (hi - lo || 1)) * (H - M.top - M.bottom);
    return { x, y, lo, hi };
  }, [points, visible]);

  if (points.length === 0)
    return <p className="text-sm text-muted-foreground">Nessun dato nel periodo.</p>;
  const { x, y, lo, hi } = geometry;
  const ticks = Array.from({ length: 5 }, (_, i) => lo + ((hi - lo) / 4) * i);
  const current = active === null ? points[points.length - 1] : points[active];
  const labelEvery = Math.max(1, Math.ceil(points.length / 8));

  const path = (s: Series) => {
    let d = "";
    let pen = false;
    points.forEach((p, i) => {
      const v = num(s.value(p));
      if (v === null) {
        pen = false;
        return;
      }
      d += `${pen ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)} `;
      pen = true;
    });
    return d.trim();
  };

  const onKey = (event: KeyboardEvent<SVGSVGElement>) => {
    if (event.key === "ArrowRight" || event.key === "ArrowLeft") {
      event.preventDefault();
      const step = event.key === "ArrowRight" ? 1 : -1;
      setActive((cur) =>
        Math.min(points.length - 1, Math.max(0, (cur ?? points.length - 1) + step)),
      );
    }
  };

  return (
    <div className="space-y-3" data-testid="trend">
      <div className="flex flex-wrap gap-2" role="group" aria-label="Serie del trend">
        {SERIES.map((s) => {
          const on = !hidden.has(s.key);
          return (
            <button
              key={s.key}
              type="button"
              aria-pressed={on}
              onClick={() =>
                setHidden((cur) => {
                  const next = new Set(cur);
                  if (next.has(s.key)) next.delete(s.key);
                  else next.add(s.key);
                  return next;
                })
              }
              className={cn(
                "inline-flex items-center gap-2 rounded-full border px-2.5 py-1 text-xs font-medium transition-colors",
                on
                  ? "border-border bg-background"
                  : "border-dashed border-border text-muted-foreground opacity-60",
              )}
            >
              <svg width="26" height="8" aria-hidden>
                <line
                  x1="0"
                  y1="4"
                  x2="26"
                  y2="4"
                  stroke={s.color}
                  strokeWidth={s.width}
                  strokeDasharray={s.dash}
                />
              </svg>
              {s.label}
            </button>
          );
        })}
      </div>

      <svg
        viewBox={`0 0 ${W} ${H}`}
        role="img"
        tabIndex={0}
        aria-label="Trend dell'IAA nel tempo: banca e quattro ambiti. Usa le frecce per scorrere i punti."
        className="h-auto w-full text-muted-foreground focus-visible:outline-none"
        onKeyDown={onKey}
        onMouseLeave={() => setActive(null)}
      >
        {ticks.map((t) => (
          <g key={t}>
            <line
              x1={M.left}
              x2={W - M.right}
              y1={y(t)}
              y2={y(t)}
              stroke="hsl(var(--border))"
              strokeDasharray="3 4"
            />
            <text x={M.left - 8} y={y(t) + 4} textAnchor="end" fontSize="11" fill="currentColor">
              {Math.round(t)}%
            </text>
          </g>
        ))}
        {points.map((p, i) =>
          i % labelEvery === 0 || i === points.length - 1 ? (
            <text
              key={p.date}
              x={x(i)}
              y={H - 10}
              textAnchor="middle"
              fontSize="11"
              fill="currentColor"
            >
              {shortDate(p.date)}
            </text>
          ) : null,
        )}
        {active !== null && (
          <line
            x1={x(active)}
            x2={x(active)}
            y1={M.top}
            y2={H - M.bottom}
            stroke="hsl(var(--foreground))"
            strokeOpacity="0.35"
          />
        )}
        {visible.map((s) => (
          <path
            key={s.key}
            d={path(s)}
            fill="none"
            stroke={s.color}
            strokeWidth={s.width}
            strokeDasharray={s.dash}
            strokeLinejoin="round"
          />
        ))}
        {visible
          .filter((s) => s.key !== "banca")
          .flatMap((s) =>
            points.map((p, i) => {
              const v = num(s.value(p));
              return v === null ? null : (
                <circle key={`${s.key}-${p.date}`} cx={x(i)} cy={y(v)} r={2.5} fill={s.color} />
              );
            }),
          )}
        {points.map((p, i) => {
          const v = num(p.iaa);
          return v === null || hidden.has("banca") ? null : (
            <circle
              key={p.date}
              cx={x(i)}
              cy={y(v)}
              r={active === i ? 5 : 3}
              fill="hsl(var(--accent))"
              stroke="hsl(var(--card))"
              strokeWidth="1.5"
            />
          );
        })}
        {points.map((p, i) => (
          <rect
            key={`hit-${p.date}`}
            x={x(i) - 10}
            y={M.top}
            width={20}
            height={H - M.top - M.bottom}
            fill="transparent"
            onMouseEnter={() => setActive(i)}
            data-testid={`trend-hit-${p.date}`}
          />
        ))}
      </svg>

      <div
        role="status"
        aria-live="polite"
        data-testid="trend-readout"
        className="grid min-h-[4.5rem] gap-x-6 gap-y-1 rounded-lg border border-border bg-background px-4 py-3 text-sm sm:grid-cols-[auto_1fr]"
      >
        <p className="font-semibold">
          {formatDate(current?.date)}
          <span className="ml-2 text-xs font-normal text-muted-foreground">
            {current?.projects} progetti avviati
          </span>
        </p>
        <p className="flex flex-wrap gap-x-4 gap-y-1 tabular-nums">
          {SERIES.map((s) => (
            <span
              key={s.key}
              className={hidden.has(s.key) ? "text-muted-foreground line-through" : ""}
            >
              {s.label}: <strong>{current ? pct(s.value(current)) : "n.d."}</strong>
            </span>
          ))}
        </p>
      </div>

      <button
        type="button"
        className="text-xs font-medium text-accent hover:underline"
        aria-expanded={table}
        onClick={() => setTable((v) => !v)}
      >
        {table ? "Nascondi la tabella dei dati" : "Mostra la tabella dei dati"}
      </button>
      {table && (
        <div
          className="max-h-64 overflow-auto rounded-lg border border-border"
          role="region"
          aria-label="Tabella dei dati del trend"
          tabIndex={0}
        >
          <table className="w-full text-xs" data-testid="trend-table">
            <caption className="sr-only">IAA as-of per data</caption>
            <thead className="sticky top-0 bg-muted text-left uppercase tracking-wide text-muted-foreground">
              <tr>
                <th scope="col" className="px-3 py-2">
                  Data
                </th>
                <th scope="col" className="px-3 py-2">
                  Progetti
                </th>
                {SERIES.map((s) => (
                  <th key={s.key} scope="col" className="px-3 py-2">
                    {s.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border tabular-nums">
              {points.map((p) => (
                <tr key={p.date}>
                  <th scope="row" className="px-3 py-1.5 text-left font-normal">
                    {formatDate(p.date)}
                  </th>
                  <td className="px-3 py-1.5">{p.projects}</td>
                  {SERIES.map((s) => (
                    <td key={s.key} className="px-3 py-1.5">
                      {pct(s.value(p))}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
