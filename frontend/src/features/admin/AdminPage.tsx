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
      <div className="space-y-3">
        <h2 className="text-lg font-semibold">Parametri KPI</h2>
        <KpiSettingsPanel />
      </div>
      <div className="space-y-3">
        <h2 className="text-lg font-semibold">Utenti</h2>
        <UsersPanel />
      </div>
      <div className="space-y-3">
        <h2 className="text-lg font-semibold">Matrice ruoli × capability</h2>
        <CapabilityMatrixPanel />
      </div>
      {canManageBackups(session) && (
        <div className="space-y-3">
          <h2 className="text-lg font-semibold">Database & Backup</h2>
          <DatabaseBackupPanel />
        </div>
      )}
    </section>
  );
}
