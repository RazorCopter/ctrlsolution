import { PageHeader } from "@/components/PageHeader";
import { useSession } from "@/features/auth/session";
import { canManageBackups } from "@/lib/permissions";
import { CapabilityMatrixPanel } from "./CapabilityMatrixPanel";
import { DatabaseBackupPanel } from "./DatabaseBackupPanel";
import { KpiSettingsPanel } from "./KpiSettingsPanel";
import { UsersPanel } from "./UsersPanel";

/** M5 B2.2: utenti e matrice ruoli×capability sono editabili da qui (prima erano in sola
 * visualizzazione: le API di scrittura erano già attive, mancava solo l'interfaccia). */
export function AdminPage() {
  const { session } = useSession();
  return (
    <section className="space-y-8">
      <PageHeader
        eyebrow="Amministrazione"
        title="Parametri, utenti e ruoli"
        description="Parametri dei KPI, account locali (Entra ID resta predisposto, da attivare in M5), matrice ruoli × capability e stato di database/backup."
      />
      <div className="space-y-4">
        <h2 className="border-b border-border pb-2 text-sm font-semibold uppercase tracking-widest text-muted-foreground">
          Parametri KPI
        </h2>
        <KpiSettingsPanel />
      </div>
      <div className="space-y-4">
        <h2 className="border-b border-border pb-2 text-sm font-semibold uppercase tracking-widest text-muted-foreground">
          Utenti
        </h2>
        <UsersPanel />
      </div>
      <div className="space-y-4">
        <h2 className="border-b border-border pb-2 text-sm font-semibold uppercase tracking-widest text-muted-foreground">
          Matrice ruoli × capability
        </h2>
        <CapabilityMatrixPanel />
      </div>
      {canManageBackups(session) && (
        <div className="space-y-4">
          <h2 className="border-b border-border pb-2 text-sm font-semibold uppercase tracking-widest text-muted-foreground">
            Database & Backup
          </h2>
          <DatabaseBackupPanel />
        </div>
      )}
    </section>
  );
}
