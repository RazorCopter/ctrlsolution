import { useQuery } from "@tanstack/react-query";
import { ChevronRight } from "lucide-react";
import { useState } from "react";

import { LoadingState } from "@/components/UiState";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";

import { FIELD_LABEL, type CatalogDiff, type CatalogVersion } from "./types";

/** Differenze di una versione rispetto alla precedente pubblicata (per codice di controllo). */
export function DiffPanel({ version }: { version: CatalogVersion }) {
  const [open, setOpen] = useState(version.status === "DRAFT");
  const diff = useQuery({
    queryKey: ["catalog-diff", version.id, version.definitions.length, version.changelog],
    queryFn: () => api.get<CatalogDiff>(`/catalog/versions/${version.id}/diff`),
    enabled: open,
  });
  const data = diff.data;
  return (
    <section className="rounded-xl border border-border bg-card" data-testid="catalog-diff">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className="ease-out-soft flex w-full items-center gap-2 rounded-xl px-4 py-3 text-left text-sm font-medium transition-colors duration-fast hover:bg-muted/60"
      >
        <ChevronRight
          className={cn(
            "ease-out-soft size-4 shrink-0 transition-transform duration-base",
            open && "rotate-90",
          )}
          aria-hidden
        />
        Differenze rispetto alla versione precedente
        {data && (
          <span className="ml-2 whitespace-nowrap rounded-full bg-sunken px-2 py-0.5 text-xs font-normal text-muted-foreground">
            {data.against ? `${data.total} rispetto a ${data.against}` : "prima versione"}
          </span>
        )}
      </button>
      {open && diff.isLoading && (
        <div className="border-t border-border px-4 py-3">
          <LoadingState rows={2} />
        </div>
      )}
      {open && data && (
        <div className="space-y-3 border-t border-border px-4 py-3 text-sm">
          {data.total === 0 && <p className="text-muted-foreground">Nessuna differenza.</p>}
          {data.added.length > 0 && (
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-ok">Aggiunti</p>
              <ul className="mt-1 space-y-0.5">
                {data.added.map((d) => (
                  <li key={d.code} className="break-words">
                    <span className="font-mono font-semibold">{d.code}</span> {d.title}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {data.removed.length > 0 && (
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-danger">Rimossi</p>
              <ul className="mt-1 space-y-0.5">
                {data.removed.map((d) => (
                  <li key={d.code} className="break-words">
                    <span className="font-mono font-semibold">{d.code}</span> {d.title}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {data.changed.length > 0 && (
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-warn">Modificati</p>
              <ul className="mt-1 space-y-0.5">
                {data.changed.map((d) => (
                  <li key={d.code}>
                    <span className="font-mono font-semibold">{d.code}</span>{" "}
                    <span className="text-muted-foreground">
                      {d.fields.map((f) => FIELD_LABEL[f] ?? f).join(", ")}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
