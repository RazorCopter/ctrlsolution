import { Link } from "react-router-dom";

import { KpiCard } from "@/components/KpiCard";
import { PageHeader } from "@/components/PageHeader";
import { ErrorState, LoadingState } from "@/components/UiState";
import { useSession } from "@/features/auth/session";
import { canRunImports } from "@/lib/permissions";
import { useList } from "@/lib/useList";

interface ProjectRow {
  id: string;
  status: string;
}
interface CatalogRow {
  code: string;
  status: string;
  definitions: unknown[];
}
interface AnomalyRow {
  id: string;
  decision: string;
}

export function HomePage() {
  const { session } = useSession();
  const projects = useList<ProjectRow>("projects", "/projects");
  const catalog = useList<CatalogRow>("catalog", "/catalog/versions");
  const anomalies = useList<AnomalyRow>("anomalies", "/imports/anomalies", canRunImports(session));

  if (projects.isError || catalog.isError) {
    return <ErrorState title="Dati non disponibili" detail="Riprova tra poco." />;
  }
  if (projects.isLoading || catalog.isLoading) return <LoadingState />;

  const published = catalog.data?.find((v) => v.status === "PUBLISHED");
  const pending = anomalies.data?.filter((a) => a.decision === "").length;
  return (
    <section className="space-y-6">
      <PageHeader
        eyebrow="Panoramica"
        title="Controlli di aderenza architetturale"
        description="La dashboard KPI (IAA, heatmap, trend) arriva con la milestone M3; qui lo stato dei dati importati."
      />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          label="Progetti censiti"
          value={projects.data?.length ?? 0}
          hint="importati da Excel"
        />
        <KpiCard
          label="Catalogo controlli"
          value={published ? published.code : "-"}
          hint={`${published?.definitions.length ?? 0} controlli pubblicati`}
        />
        {pending !== undefined && (
          <KpiCard
            label="Anomalie da decidere"
            value={pending}
            tone={pending > 0 ? "warn" : "ok"}
            action={
              <Link className="text-accent underline" to="/import">
                Apri l&apos;import
              </Link>
            }
          />
        )}
      </div>
    </section>
  );
}
