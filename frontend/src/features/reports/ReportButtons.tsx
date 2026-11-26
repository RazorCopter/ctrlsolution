import { useMemo, useState } from "react";

import { Input } from "@/components/Controls";
import type { DashboardFilters } from "@/features/dashboard/filters";
import { PRESETS } from "@/features/dashboard/filters";
import type { Dashboard } from "@/features/dashboard/types";
import { formatDate } from "@/lib/dates";
import { todayIso } from "@/lib/dates";

import { GenerateReportDialog } from "./GenerateReportDialog";
import { buildPortfolioRequest, buildProjectRequest, describeFilters, isHistorical } from "./lib";

/** "Genera report PDF" sul cruscotto: usa ESATTAMENTE periodo e filtri correnti, senza reinserirli. */
export function PortfolioReportButton({
  filters,
  data,
}: {
  filters: DashboardFilters;
  data: Dashboard | undefined;
}) {
  const [appendix, setAppendix] = useState(true);
  const body = useMemo(() => buildPortfolioRequest(filters, appendix), [filters, appendix]);
  const asOf = data?.as_of ?? filters.asOf ?? todayIso();
  const active = describeFilters(filters, data?.options);
  const presetLabel = PRESETS.find((p) => p.value === filters.preset)?.label ?? filters.preset;
  return (
    <GenerateReportDialog
      triggerLabel="Genera report PDF"
      title="Report di portafoglio"
      description="Il PDF fotografa i dati della dashboard così come li stai vedendo e resta invariato nel tempo."
      body={body}
      historical={isHistorical(asOf)}
      disabled={!data}
    >
      <dl
        className="grid gap-x-4 gap-y-2 text-sm sm:grid-cols-[10rem_1fr]"
        data-testid="report-summary"
      >
        <dt className="text-muted-foreground">Report</dt>
        <dd className="font-medium">Report Portafoglio</dd>
        <dt className="text-muted-foreground">Data di riferimento</dt>
        <dd className="font-medium">{formatDate(asOf)}</dd>
        <dt className="text-muted-foreground">Periodo</dt>
        <dd className="font-medium">
          {data ? `dal ${formatDate(data.from)} al ${formatDate(data.as_of)}` : presetLabel}{" "}
          <span className="font-normal text-muted-foreground">({presetLabel})</span>
        </dd>
        <dt className="text-muted-foreground">Filtri attivi</dt>
        <dd>
          {active.length === 0 ? (
            <span className="text-muted-foreground">
              Nessun filtro: perimetro predefinito (attivi, in chiusura, sospesi).
            </span>
          ) : (
            <ul className="space-y-0.5">
              {active.map((f) => (
                <li key={f.label}>
                  <span className="text-muted-foreground">{f.label}:</span>{" "}
                  <span className="font-medium">{f.value}</span>
                </li>
              ))}
            </ul>
          )}
        </dd>
      </dl>
      <div className="rounded-lg border border-border p-3">
        <label className="flex items-start gap-2.5 text-sm">
          <Input
            type="checkbox"
            checked={appendix}
            onChange={(event) => setAppendix(event.target.checked)}
            className="mt-0.5"
          />
          <span>
            <span className="font-medium">Includi schede progetto in Appendice A</span>
            <span className="mt-0.5 block text-xs text-muted-foreground">
              L&apos;Appendice A aggiunge una scheda per ogni progetto nel perimetro.
            </span>
          </span>
        </label>
      </div>
    </GenerateReportDialog>
  );
}

/** "Genera scheda PDF" sulla pagina del progetto: kind=project per quel progetto. */
export function ProjectReportButton({
  project,
  asOf,
}: {
  project: {
    id: string;
    code: string;
    name: string;
    last_session: { seq: number; date: string } | null;
  };
  asOf?: string;
}) {
  const reference = asOf ?? todayIso();
  return (
    <GenerateReportDialog
      triggerLabel="Genera scheda PDF"
      title="Scheda progetto"
      description="Il PDF congela lo stato del progetto alla data di riferimento: matrice, punti aperti, debiti, Board e checklist di chiusura."
      body={buildProjectRequest(project.id, asOf)}
      historical={isHistorical(reference)}
    >
      <dl
        className="grid gap-x-4 gap-y-2 text-sm sm:grid-cols-[10rem_1fr]"
        data-testid="report-summary"
      >
        <dt className="text-muted-foreground">Progetto</dt>
        <dd className="font-medium">
          <span className="font-mono text-xs">{project.code}</span> {project.name}
        </dd>
        <dt className="text-muted-foreground">Data di riferimento</dt>
        <dd className="font-medium">{formatDate(reference)}</dd>
        <dt className="text-muted-foreground">Ultima verifica</dt>
        <dd className="font-medium">
          {project.last_session
            ? `Sessione #${project.last_session.seq} del ${formatDate(project.last_session.date)}`
            : "Nessuna sessione eseguita"}
        </dd>
      </dl>
    </GenerateReportDialog>
  );
}
