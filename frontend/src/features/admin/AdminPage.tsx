import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";

import { PageHeader } from "@/components/PageHeader";
import { ErrorState, LoadingState } from "@/components/UiState";
import { api } from "@/lib/api";
import { KpiSettingsPanel } from "./KpiSettingsPanel";

interface UserRow {
  id: number;
  username: string;
  first_name: string;
  last_name: string;
  is_active: boolean;
  has_usable_password: boolean;
  roles: string[];
}
interface Matrix {
  capabilities: string[];
  reserved: string[];
  roles: { key: string; label: string; capabilities: string[] }[];
}

/** M1: utenti e matrice ruoli×capability in sola visualizzazione (le API di modifica sono attive). */
export function AdminPage() {
  const { t } = useTranslation();
  const users = useQuery({
    queryKey: ["admin-users"],
    queryFn: () => api.get<{ results: UserRow[] }>("/admin/users"),
  });
  const matrix = useQuery({
    queryKey: ["admin-matrix"],
    queryFn: () => api.get<Matrix>("/admin/roles/capabilities"),
  });
  return (
    <section className="space-y-8">
      <PageHeader
        eyebrow="Amministrazione"
        title="Parametri, utenti e ruoli"
        description="Parametri dei KPI, account locali (Entra ID resta predisposto, da attivare in M5) e matrice ruoli × capability."
      />
      <div className="space-y-3">
        <h2 className="text-lg font-semibold">Parametri KPI</h2>
        <KpiSettingsPanel />
      </div>
      <div className="space-y-3">
        <h2 className="text-lg font-semibold">Utenti</h2>
        {users.isLoading && <LoadingState />}
        {users.isError && <ErrorState title="Impossibile caricare gli utenti" />}
        {users.data && (
          <div className="overflow-auto rounded-lg border border-border bg-card">
            <table className="w-full text-sm">
              <thead className="bg-muted text-left text-xs uppercase tracking-wide text-muted-foreground">
                <tr>
                  <th className="px-3 py-2">Utente</th>
                  <th className="px-3 py-2">Nome</th>
                  <th className="px-3 py-2">Ruoli</th>
                  <th className="px-3 py-2">Stato</th>
                </tr>
              </thead>
              <tbody>
                {users.data.results.map((u) => (
                  <tr key={u.id} className="border-t border-border">
                    <td className="px-3 py-2 font-mono">{u.username}</td>
                    <td className="px-3 py-2">{`${u.first_name} ${u.last_name}`.trim() || "-"}</td>
                    <td className="px-3 py-2">
                      {u.roles.map((r) => t(`roles.${r}`)).join(", ") || "-"}
                    </td>
                    <td className="px-3 py-2">
                      {u.is_active ? "Attivo" : "Disattivato"}
                      {!u.has_usable_password && " · password da impostare"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
      <div className="space-y-3">
        <h2 className="text-lg font-semibold">Matrice ruoli × capability</h2>
        {matrix.isLoading && <LoadingState />}
        {matrix.isError && <ErrorState title="Impossibile caricare la matrice" />}
        {matrix.data && (
          <div className="overflow-auto rounded-lg border border-border bg-card">
            <table className="w-full text-sm">
              <thead className="bg-muted text-left text-xs uppercase tracking-wide text-muted-foreground">
                <tr>
                  <th className="px-3 py-2">Capability</th>
                  {matrix.data.roles.map((r) => (
                    <th key={r.key} className="px-3 py-2 text-center">
                      {r.label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {matrix.data.capabilities.map((capability) => (
                  <tr key={capability} className="border-t border-border">
                    <td className="px-3 py-2 font-mono">
                      {capability}
                      {matrix.data.reserved.includes(capability) && (
                        <span className="ml-2 text-xs text-muted-foreground">(solo Admin)</span>
                      )}
                    </td>
                    {matrix.data.roles.map((r) => (
                      <td key={r.key} className="px-3 py-2 text-center">
                        {r.capabilities.includes(capability) ? (
                          <span aria-label="Sì">✔</span>
                        ) : (
                          <span aria-label="No" className="text-muted-foreground">
                            –
                          </span>
                        )}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
