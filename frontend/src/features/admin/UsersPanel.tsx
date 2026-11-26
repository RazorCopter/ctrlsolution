import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { KeyRound, Loader2, Plus, UserCog } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { Button, Input } from "@/components/Controls";
import { Field } from "@/components/Field";
import { Modal } from "@/components/Modal";
import { ErrorState, LoadingState } from "@/components/UiState";
import { errorMessage } from "@/features/projects/queries";
import { api } from "@/lib/api";

interface UserRow {
  id: number;
  username: string;
  first_name: string;
  last_name: string;
  email: string;
  is_active: boolean;
  is_superuser: boolean;
  has_usable_password: boolean;
  roles: string[];
  last_login: string | null;
}
interface RolesCatalog {
  roles: { key: string; label: string }[];
  results: UserRow[];
}

/** Account importati dall'Excel (M1, IL-015) non hanno mai una password: non sono "disattivati",
 * semplicemente non possono ancora accedere. Attivarli = impostare una password, non duplicarli. */
function accountState(user: UserRow): "senza-credenziali" | "attivo" | "disattivato" {
  if (!user.has_usable_password) return "senza-credenziali";
  return user.is_active ? "attivo" : "disattivato";
}

function CreateUserForm({
  roleOptions,
  onSaved,
  onCancel,
}: {
  roleOptions: { key: string; label: string }[];
  onSaved: () => void;
  onCancel: () => void;
}) {
  const [username, setUsername] = useState("");
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [selectedRoles, setSelectedRoles] = useState<string[]>([]);
  const save = useMutation({
    mutationFn: () =>
      api.post("/admin/users", {
        username,
        first_name: firstName,
        last_name: lastName,
        email,
        password,
        roles: selectedRoles,
      }),
    onSuccess: onSaved,
  });
  const toggleRole = (key: string) =>
    setSelectedRoles((prev) =>
      prev.includes(key) ? prev.filter((r) => r !== key) : [...prev, key],
    );
  return (
    <form
      className="space-y-4"
      onSubmit={(e) => {
        e.preventDefault();
        save.mutate();
      }}
    >
      <Field label="Username" required>
        <Input value={username} onChange={(e) => setUsername(e.target.value)} required />
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Nome">
          <Input value={firstName} onChange={(e) => setFirstName(e.target.value)} />
        </Field>
        <Field label="Cognome">
          <Input value={lastName} onChange={(e) => setLastName(e.target.value)} />
        </Field>
      </div>
      <Field label="Email">
        <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
      </Field>
      <Field label="Password iniziale" required description="L'utente può cambiarla in seguito.">
        <Input
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />
      </Field>
      <fieldset className="space-y-2">
        <legend className="text-sm font-medium text-foreground">Ruoli</legend>
        {roleOptions.map((r) => (
          <label key={r.key} className="flex items-center gap-2 text-sm">
            <Input
              type="checkbox"
              checked={selectedRoles.includes(r.key)}
              onChange={() => toggleRole(r.key)}
            />
            {r.label}
          </label>
        ))}
      </fieldset>
      {save.isError && (
        <p role="alert" className="text-sm text-danger">
          {errorMessage(save.error)}
        </p>
      )}
      <div className="flex justify-end gap-3">
        <Button type="button" variant="secondary" onClick={onCancel} disabled={save.isPending}>
          Annulla
        </Button>
        <Button
          type="submit"
          variant="primary"
          disabled={!username.trim() || !password || save.isPending}
        >
          {save.isPending && <Loader2 className="size-4 animate-spin" aria-hidden />} Crea utente
        </Button>
      </div>
    </form>
  );
}

function EditUserForm({
  user,
  roleOptions,
  onSaved,
  onCancel,
}: {
  user: UserRow;
  roleOptions: { key: string; label: string }[];
  onSaved: () => void;
  onCancel: () => void;
}) {
  const [selectedRoles, setSelectedRoles] = useState<string[]>(user.roles);
  const [isActive, setIsActive] = useState(user.is_active);
  const save = useMutation({
    mutationFn: () =>
      api.patch(`/admin/users/${user.id}`, { roles: selectedRoles, is_active: isActive }),
    onSuccess: onSaved,
  });
  const toggleRole = (key: string) =>
    setSelectedRoles((prev) =>
      prev.includes(key) ? prev.filter((r) => r !== key) : [...prev, key],
    );
  return (
    <form
      className="space-y-4"
      onSubmit={(e) => {
        e.preventDefault();
        save.mutate();
      }}
    >
      <label className="flex items-center gap-2 text-sm">
        <Input type="checkbox" checked={isActive} onChange={(e) => setIsActive(e.target.checked)} />
        Account attivo
      </label>
      <fieldset className="space-y-2">
        <legend className="text-sm font-medium text-foreground">Ruoli</legend>
        {roleOptions.map((r) => (
          <label key={r.key} className="flex items-center gap-2 text-sm">
            <Input
              type="checkbox"
              checked={selectedRoles.includes(r.key)}
              onChange={() => toggleRole(r.key)}
            />
            {r.label}
          </label>
        ))}
      </fieldset>
      {save.isError && (
        <p role="alert" className="text-sm text-danger">
          {errorMessage(save.error)}
        </p>
      )}
      <div className="flex justify-end gap-3">
        <Button type="button" variant="secondary" onClick={onCancel} disabled={save.isPending}>
          Annulla
        </Button>
        <Button type="submit" variant="primary" disabled={save.isPending}>
          {save.isPending && <Loader2 className="size-4 animate-spin" aria-hidden />} Salva
        </Button>
      </div>
    </form>
  );
}

function PasswordForm({
  user,
  onSaved,
  onCancel,
}: {
  user: UserRow;
  onSaved: () => void;
  onCancel: () => void;
}) {
  const [password, setPassword] = useState("");
  const save = useMutation({
    mutationFn: () => api.post(`/admin/users/${user.id}/password`, { password }),
    onSuccess: onSaved,
  });
  return (
    <form
      className="space-y-4"
      onSubmit={(e) => {
        e.preventDefault();
        save.mutate();
      }}
    >
      <Field label={`Nuova password per ${user.username}`} required>
        <Input
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />
      </Field>
      {save.isError && (
        <p role="alert" className="text-sm text-danger">
          {errorMessage(save.error)}
        </p>
      )}
      <div className="flex justify-end gap-3">
        <Button type="button" variant="secondary" onClick={onCancel} disabled={save.isPending}>
          Annulla
        </Button>
        <Button type="submit" variant="primary" disabled={!password || save.isPending}>
          {save.isPending && <Loader2 className="size-4 animate-spin" aria-hidden />} Imposta
          password
        </Button>
      </div>
    </form>
  );
}

/** M5 B2.2: elenco utenti con stato/ruoli reali, creazione, attivazione/disattivazione, reset
 * password e assegnazione ruoli. Nessuna password/hash/token è mai mostrato: solo lo stato
 * "ha una password impostata" (`has_usable_password`). */
export function UsersPanel() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [creating, setCreating] = useState(false);
  const [editingUser, setEditingUser] = useState<UserRow | null>(null);
  const [resetTarget, setResetTarget] = useState<UserRow | null>(null);

  const catalog = useQuery({
    queryKey: ["admin-users"],
    queryFn: () => api.get<RolesCatalog>("/admin/users"),
  });

  const invalidate = async () => {
    await queryClient.invalidateQueries({ queryKey: ["admin-users"] });
    setCreating(false);
    setEditingUser(null);
    setResetTarget(null);
  };

  if (catalog.isLoading) return <LoadingState />;
  if (catalog.isError || !catalog.data)
    return <ErrorState title="Impossibile caricare gli utenti" />;
  const roleOptions = catalog.data.roles;

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <p className="text-sm text-muted-foreground">
          Account locali (Entra ID resta predisposto, da attivare in M5): stato, ruoli e permessi
          effettivi.
        </p>
        <Button variant="primary" onClick={() => setCreating(true)}>
          <Plus className="size-4" aria-hidden /> Nuovo utente
        </Button>
      </div>
      <div className="overflow-auto rounded-lg border border-border bg-card">
        <table className="w-full text-sm">
          <thead className="bg-muted text-left text-xs uppercase tracking-wide text-muted-foreground">
            <tr>
              <th className="px-3 py-2">Utente</th>
              <th className="px-3 py-2">Nome</th>
              <th className="px-3 py-2">Ruoli</th>
              <th className="px-3 py-2">Stato</th>
              <th className="px-3 py-2" />
            </tr>
          </thead>
          <tbody>
            {catalog.data.results.map((u) => {
              const state = accountState(u);
              return (
                <tr key={u.id} className="border-t border-border">
                  <td className="px-3 py-2 font-mono">{u.username}</td>
                  <td className="px-3 py-2">{`${u.first_name} ${u.last_name}`.trim() || "-"}</td>
                  <td className="px-3 py-2">
                    {u.roles.map((r) => t(`roles.${r}`)).join(", ") || "-"}
                  </td>
                  <td className="px-3 py-2">
                    {state === "senza-credenziali" && (
                      <span className="text-muted-foreground">Importato, senza credenziali</span>
                    )}
                    {state === "attivo" && <span className="text-ok">Attivo</span>}
                    {state === "disattivato" && <span className="text-danger">Disattivato</span>}
                  </td>
                  <td className="px-3 py-2 text-right">
                    <div className="flex justify-end gap-1">
                      <Button
                        variant="plain"
                        className="px-2 py-1"
                        title="Ruoli e stato"
                        onClick={() => setEditingUser(u)}
                      >
                        <UserCog className="size-4" aria-hidden />
                      </Button>
                      <Button
                        variant="plain"
                        className="px-2 py-1"
                        title={
                          state === "senza-credenziali"
                            ? "Imposta la prima password per attivarlo"
                            : "Reimposta password"
                        }
                        onClick={() => setResetTarget(u)}
                      >
                        <KeyRound className="size-4" aria-hidden />
                      </Button>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {creating && (
        <Modal open onOpenChange={(v) => !v && setCreating(false)} title="Nuovo utente">
          <CreateUserForm
            roleOptions={roleOptions}
            onSaved={() => void invalidate()}
            onCancel={() => setCreating(false)}
          />
        </Modal>
      )}
      {editingUser && (
        <Modal
          open
          onOpenChange={(v) => !v && setEditingUser(null)}
          title={`Ruoli e stato · ${editingUser.username}`}
        >
          <EditUserForm
            user={editingUser}
            roleOptions={roleOptions}
            onSaved={() => void invalidate()}
            onCancel={() => setEditingUser(null)}
          />
        </Modal>
      )}
      {resetTarget && (
        <Modal open onOpenChange={(v) => !v && setResetTarget(null)} title="Reimposta password">
          <PasswordForm
            user={resetTarget}
            onSaved={() => void invalidate()}
            onCancel={() => setResetTarget(null)}
          />
        </Modal>
      )}
    </div>
  );
}
