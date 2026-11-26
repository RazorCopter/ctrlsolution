import { expect, test } from "@playwright/test";

import { expectAccessible, login } from "./helpers";

/**
 * E2E M5 B2.2 Blocco B · Database & Backup (Amministrazione): stato sistema, backup
 * applicativo, verifica integrità, ultimo import. Su database dedicato `archgate_e2e`
 * (mai l'istanza Azure attiva, mai quello di sviluppo). Nessun reset distruttivo qui: il reset
 * è testato separatamente, solo via `manage.py` su un database usa-e-getta (backend).
 */

test("Admin: apre Database & Backup, crea un backup, verifica l'integrità e vede l'ultimo import", async ({
  page,
}) => {
  await login(page, "demo.admin");
  await page.goto("/amministrazione");
  const panel = page.getByTestId("database-backup-panel");
  await expect(panel).toBeVisible();

  // Stato sistema visibile.
  await expect(panel.getByRole("heading", { name: "Database", exact: true })).toBeVisible();
  await expect(panel.getByRole("heading", { name: "MEDIA_ROOT", exact: true })).toBeVisible();

  await expectAccessible(page, "Amministrazione · Database & Backup (stato)");

  // Crea un backup applicativo reale.
  await panel.getByRole("button", { name: "Crea backup" }).click();
  const outcome = panel.getByRole("status").filter({ hasText: "READY" });
  await expect(outcome).toBeVisible({ timeout: 30_000 });

  // Storico aggiornato con il nuovo backup.
  const row = panel.locator("table tbody tr").first();
  await expect(row).toBeVisible();

  // Verifica integrità: nessun ripristino viene eseguito, solo un esito.
  await row.getByRole("button", { name: "Verifica integrità" }).click();
  await expect(panel.getByText(/INTEGRO/)).toBeVisible();

  // Piano di ripristino: solo informazioni, nessuna azione distruttiva disponibile da qui.
  await row.getByRole("button", { name: "Prepara ripristino" }).click();
  await expect(panel.getByText(/restore\.sh/)).toBeVisible();
  await expect(panel.getByRole("button", { name: /^Ripristina/i })).toHaveCount(0);

  // Ultimo import, riuso della funzione esistente (non duplicata qui).
  await expect(panel.getByRole("heading", { name: "Import" })).toBeVisible();

  // Reset ambiente: in questo ambiente E2E ALLOW_TEST_RESET non è impostato -> disattivato.
  await expect(panel.getByText(/non è disponibile in questo ambiente/i)).toBeVisible();
});

test("un ruolo non Admin non vede la sezione Database & Backup", async ({ page }) => {
  await login(page, "demo.lead");
  await page.goto("/amministrazione");
  await expect(page.getByTestId("database-backup-panel")).toHaveCount(0);
});
