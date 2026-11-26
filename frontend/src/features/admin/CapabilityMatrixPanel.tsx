import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, Save } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/Controls";
import { ErrorState, LoadingState } from "@/components/UiState";
import { errorMessage } from "@/features/projects/queries";
import { api } from "@/lib/api";

interface Matrix {
  capabilities: string[];
  reserved: string[];
  roles: { key: string; label: string; capabilities: string[] }[];
}

const ADMIN_ROLE = "admin";

/** M5 B2.2: matrice ruoli × capability editabile (prima era sola lettura). Admin resta
 * non modificabile (sempre tutte le capability) e le capability riservate (solo Admin) non
 * sono selezionabili per nessun altro ruolo: stesso vincolo già applicato dal backend. */
export function CapabilityMatrixPanel() {
  const queryClient = useQueryClient();
  const matrix = useQuery({
    queryKey: ["admin-matrix"],
    queryFn: () => api.get<Matrix>("/admin/roles/capabilities"),
  });
  const [editingRole, setEditingRole] = useState<string | null>(null);
  const [selected, setSelected] = useState<Set<string>>(new Set());

  const startEdit = (role: string, current: string[]) => {
    setEditingRole(role);
    setSelected(new Set(current));
  };

  const save = useMutation({
    mutationFn: (role: string) =>
      api.put("/admin/roles/capabilities", { role, capabilities: Array.from(selected) }),
    onSuccess: async () => {
      setEditingRole(null);
      await queryClient.invalidateQueries({ queryKey: ["admin-matrix"] });
    },
  });

  if (matrix.isLoading) return <LoadingState />;
  if (matrix.isError || !matrix.data) return <ErrorState title="Impossibile caricare la matrice" />;
  const data = matrix.data;

  const toggle = (capability: string) =>
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(capability)) next.delete(capability);
      else next.add(capability);
      return next;
    });

  return (
    <div className="space-y-3">
      <p className="max-w-2xl text-sm text-muted-foreground">
        Le capability riservate (solo Admin) non sono mai assegnabili ad altri ruoli, anche da
        questa matrice: la stessa regola è applicata dal server.
      </p>
      <div
        className="overflow-auto rounded-lg border border-border bg-card"
        role="region"
        aria-label="Matrice ruoli per capability"
        tabIndex={0}
      >
        <table className="w-full min-w-[36rem] text-sm">
          <thead className="bg-muted text-left text-xs uppercase tracking-wide text-muted-foreground">
            <tr>
              <th className="px-3 py-2">Capability</th>
              {data.roles.map((r) => (
                <th key={r.key} className="px-3 py-2 text-center">
                  {r.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.capabilities.map((capability) => {
              const reserved = data.reserved.includes(capability);
              return (
                <tr key={capability} className="border-t border-border">
                  <td className="px-3 py-2 font-mono">
                    {capability}
                    {reserved && (
                      <span className="ml-2 whitespace-nowrap rounded-full border border-accent/30 bg-accent-subtle px-2 py-0.5 text-xs font-medium text-accent">
                        (solo Admin)
                      </span>
                    )}
                  </td>
                  {data.roles.map((r) => {
                    const isAdminRole = r.key === ADMIN_ROLE;
                    const editingThis = editingRole === r.key;
                    const checked = editingThis
                      ? selected.has(capability)
                      : r.capabilities.includes(capability);
                    const disabled = isAdminRole || reserved || !editingThis;
                    return (
                      <td key={r.key} className="px-3 py-2 text-center">
                        <input
                          type="checkbox"
                          aria-label={`${capability} per ${r.label}`}
                          checked={checked}
                          disabled={disabled}
                          onChange={() => toggle(capability)}
                          className="size-4 accent-accent disabled:opacity-40"
                        />
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
          <tfoot>
            <tr className="border-t border-border">
              <td className="px-3 py-2" />
              {data.roles.map((r) => (
                <td key={r.key} className="px-3 py-2 text-center">
                  {r.key === ADMIN_ROLE ? null : editingRole === r.key ? (
                    <div className="flex justify-center gap-2">
                      <Button
                        variant="secondary"
                        className="px-2 py-1 text-xs"
                        onClick={() => setEditingRole(null)}
                        disabled={save.isPending}
                      >
                        Annulla
                      </Button>
                      <Button
                        variant="primary"
                        className="px-2 py-1 text-xs"
                        onClick={() => save.mutate(r.key)}
                        disabled={save.isPending}
                      >
                        {save.isPending ? (
                          <Loader2 className="size-3 animate-spin" aria-hidden />
                        ) : (
                          <Save className="size-3" aria-hidden />
                        )}
                      </Button>
                    </div>
                  ) : (
                    <Button
                      variant="secondary"
                      className="px-2 py-1 text-xs"
                      onClick={() => startEdit(r.key, r.capabilities)}
                    >
                      Modifica
                    </Button>
                  )}
                </td>
              ))}
            </tr>
          </tfoot>
        </table>
      </div>
      {save.isError && (
        <p
          role="alert"
          className="rounded-lg border border-danger/30 bg-danger-subtle p-3 text-sm text-danger"
        >
          {errorMessage(save.error)}
        </p>
      )}
    </div>
  );
}
