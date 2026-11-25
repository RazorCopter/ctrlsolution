import path from "node:path";

import { expect, test } from "@playwright/test";

import {
  apiGet,
  apiSend,
  exactLabel,
  executeViaApi,
  expectAccessible,
  login,
  seedProject,
  shot,
  switchUser,
} from "./helpers";

/**
 * E2E M2b · catalogo (R6), import da interfaccia (IL-008), pianificazione massiva (IL-024),
 * evidenze su sessioni eseguite (IL-022), applicabilità dal progetto (IL-023), export Excel.
 * I test sono in serie: condividono il DB E2E.
 */
test.describe.configure({ mode: "serial" });

const FIXTURES = path.resolve("e2e/fixtures"); // cwd = frontend/

test("catalogo: bozza → modifica → differenze → pubblicazione (R6)", async ({ page }) => {
  await login(page, "demo.lead");
  await page.getByRole("navigation").getByRole("link", { name: "Catalogo" }).click();
  await expect(page.getByTestId("catalog-summary")).toContainText("Pubblicata");
  await expect(page.getByTestId("catalog-summary")).toContainText("Versione non modificabile (R6)");
  await expect(page.getByRole("button", { name: "Modifica AA-02" })).toHaveCount(0);

  await page.getByRole("button", { name: "Nuova bozza" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Crea bozza" }).click();
  await expect(page.getByTestId("catalog-summary")).toContainText("Bozza");
  await expect(page.getByTestId("catalog-summary")).toContainText("Versione 2026.2");

  await page.getByRole("button", { name: "Modifica AA-02" }).click();
  const title = page.getByRole("dialog").getByLabel(exactLabel("Titolo"));
  await title.fill("Aderenza della progettazione a Pattern, Linee guida e standard di sicurezza");
  await page.getByRole("dialog").getByRole("button", { name: "Salva controllo" }).click();
  await expect(page.getByTestId("def-AA-02")).toContainText("standard di sicurezza");
  await expect(page.getByTestId("catalog-diff")).toContainText("AA-02");
  await expect(page.getByTestId("catalog-diff")).toContainText("titolo");
  await expectAccessible(page, "catalogo · bozza");
  await shot(page, "07-catalogo-bozza");

  await page.getByRole("button", { name: "Pubblica", exact: true }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByRole("button", { name: "Pubblica", exact: true })).toBeDisabled(); // serve il changelog
  await dialog
    .getByLabel(exactLabel("Changelog"))
    .fill("AA-02: aggiunto il riferimento agli standard di sicurezza.");
  await dialog.getByRole("button", { name: "Pubblica", exact: true }).click();
  await expect(page.getByTestId("catalog-summary")).toContainText("Pubblicata");
  await expect(page.getByTestId("catalog-summary")).toContainText("Versione non modificabile (R6)");
  await expect(page.getByRole("button", { name: "Modifica AA-02" })).toHaveCount(0);
  await shot(page, "08-catalogo-pubblicato");

  // la versione precedente resta com'era
  await page.getByLabel("Versione del catalogo").selectOption("2026.1");
  await expect(page.getByTestId("def-AA-02")).not.toContainText("standard di sicurezza");
});

test("import da interfaccia: anteprima → applica → pianificazione massiva", async ({ page }) => {
  await login(page, "demo.admin");
  await page.getByRole("navigation").getByRole("link", { name: "Import Excel" }).click();
  await page
    .locator('input[type="file"]')
    .setInputFiles(path.join(FIXTURES, "e2e-import-uno.xlsx"));
  await page.getByRole("button", { name: "Anteprima" }).click();

  const preview = page.getByTestId("import-preview");
  await expect(preview).toContainText("0. E2E Import Uno");
  await expect(preview).toContainText("Nuovo progetto");
  await expect(preview.getByText("Progetti nel file").locator("..")).toContainText("1");
  await expectAccessible(page, "import · anteprima");
  await shot(page, "09-import-anteprima");
  // l'anteprima non ha scritto nulla
  await page.getByRole("navigation").getByRole("link", { name: "Progetti" }).click();
  await expect(page.getByText("E2E Import Uno")).toHaveCount(0);
  await page.getByRole("navigation").getByRole("link", { name: "Import Excel" }).click();

  await page
    .locator('input[type="file"]')
    .setInputFiles(path.join(FIXTURES, "e2e-import-uno.xlsx"));
  await page.getByRole("button", { name: "Anteprima" }).click();
  await page.getByRole("button", { name: "Applica import…" }).click();
  await expect(page.getByTestId("confirm-hash")).toHaveText(/^[0-9a-f]{16}…$/);
  await page.getByRole("dialog").getByRole("button", { name: "Applica import" }).click();
  await expect(page.getByTestId("batch-APPLIED").first()).toContainText("e2e-import-uno.xlsx");

  // IL-024: il progetto importato non ha una prossima verifica → pianificazione massiva
  await page.getByRole("navigation").getByRole("link", { name: "Progetti" }).click();
  await expect(page.getByRole("row", { name: /E2E Import Uno/ })).toContainText(
    "Senza prossima verifica",
  );
  await page.getByRole("button", { name: /Pianifica verifiche/ }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toContainText("E2E Import Uno");
  await shot(page, "10-pianifica-verifiche");
  await dialog.getByRole("button", { name: /^Pianifica \d+$/ }).click();
  await expect(page.getByTestId("batch-result")).toContainText("pianificate");
  await expect(page.getByTestId("batch-result")).toContainText("Pianificata per il");
  await dialog.getByRole("button", { name: "Chiudi" }).click();
  await expect(page.getByRole("row", { name: /E2E Import Uno/ })).not.toContainText(
    "Senza prossima verifica",
  );
});

test("import da interfaccia: rollback dell'ultimo batch", async ({ page }) => {
  await login(page, "demo.admin");
  await page.getByRole("navigation").getByRole("link", { name: "Import Excel" }).click();
  await page
    .locator('input[type="file"]')
    .setInputFiles(path.join(FIXTURES, "e2e-import-due.xlsx"));
  await page.getByRole("button", { name: "Anteprima" }).click();
  await page.getByRole("button", { name: "Applica import…" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Applica import" }).click();
  const due = page.getByTestId("batches-table").getByRole("row", { name: /e2e-import-due/ });
  await expect(due).toContainText("Applicato");

  // il batch precedente (progetto già gestito in app) non è annullabile; l'ultimo sì
  const uno = page.getByTestId("batches-table").getByRole("row", { name: /e2e-import-uno/ });
  await expect(uno.getByRole("button", { name: "Annulla import" })).toBeDisabled();
  await due.getByRole("button", { name: "Annulla import" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByRole("button", { name: "Annulla import" })).toBeDisabled(); // serve il motivo
  await dialog.getByLabel("Motivo").fill("Prova di rollback E2E");
  await dialog.getByRole("button", { name: "Annulla import" }).click();
  await expect(due).toContainText("Annullato");
  await expect(due).toContainText("Prova di rollback E2E");
  await shot(page, "11-import-rollback");

  await page.getByRole("navigation").getByRole("link", { name: "Progetti" }).click();
  await expect(page.getByText("E2E Import Due")).toHaveCount(0);
  await expect(page.getByText("E2E Import Uno").first()).toBeVisible();
});

test("evidenze su sessione eseguita (IL-022) e applicabilità dal progetto (IL-023)", async ({
  page,
}) => {
  await login(page, "demo.architect");
  const { project, session } = await seedProject(page, "Evidenze e applicabilità E2E");
  const pre01 = session.assessments.find((a) => a.code === "PRE-01");
  await executeViaApi(page, session.id);
  await apiSend(page, "post", `/assessments/${pre01?.id}/evidences`, {
    title: "Mail ITSO",
    url: "https://example.org/mail-itso",
  });

  // owner: può aggiungere un'evidenza a sessione eseguita ma non toglierla
  await page.goto(`/progetti/${project.id}/sessioni/${session.id}`);
  const row = page.getByTestId("row-PRE-01");
  await row.getByRole("button", { name: /Nota, owner, evidenze/ }).click();
  await expect(row.getByRole("link", { name: "Mail ITSO" })).toBeVisible();
  await expect(row.getByRole("button", { name: "Rimuovi l'evidenza Mail ITSO" })).toHaveCount(0);
  await row.getByRole("button", { name: "Aggiungi link" }).click();
  await row.getByLabel("Titolo", { exact: true }).fill("Verbale tardivo");
  await row.getByLabel("Indirizzo (http/https)").fill("https://example.org/verbale-tardivo");
  await row.getByRole("button", { name: "Salva link" }).click();
  await expect(row.getByRole("link", { name: "Verbale tardivo" })).toBeVisible();
  await expect(row.getByRole("radio", { name: "Conforme", exact: true })).toHaveCount(0); // esiti in sola lettura

  // Lead: rimozione solo con motivo (audit)
  await switchUser(page, "demo.lead");
  await page.goto(`/progetti/${project.id}/sessioni/${session.id}`);
  const leadRow = page.getByTestId("row-PRE-01");
  await leadRow.getByRole("button", { name: /Nota, owner, evidenze/ }).click();
  await leadRow.getByRole("button", { name: "Rimuovi l'evidenza Mail ITSO" }).click();
  const remove = leadRow.getByRole("button", { name: "Rimuovi evidenza", exact: true });
  await expect(remove).toBeDisabled();
  await leadRow.getByLabel(/Motivo della rimozione/).fill("Caricata sul controllo sbagliato");
  await remove.click();
  await expect(leadRow.getByRole("link", { name: "Mail ITSO" })).toHaveCount(0);
  await expect(leadRow.getByRole("link", { name: "Verbale tardivo" })).toBeVisible();

  // IL-023: applicabilità dal progetto, vale dalla sessione successiva
  await page.goto(`/progetti/${project.id}`);
  await page.getByRole("button", { name: "Modifica applicabilità" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("checkbox", { name: "AA-05 applicabile" }).uncheck();
  await dialog.getByRole("button", { name: "Salva applicabilità" }).click();
  await expect(dialog.getByText(/Indica il motivo per: AA-05/)).toBeVisible();
  await dialog
    .getByLabel("Motivo della non applicabilità di AA-05")
    .fill("Componente dismessa nel progetto");
  await shot(page, "12-applicabilita");
  await dialog.getByRole("button", { name: "Salva applicabilità" }).click();
  await expect(dialog).toHaveCount(0);
  await expect(page.getByText("Componente dismessa nel progetto")).toBeVisible();

  const sessions = await apiGet<{ id: string; seq: number; status: string }[]>(
    page,
    `/projects/${project.id}/sessions`,
  );
  const planned = sessions.find((s) => s.status === "PIANIFICATA");
  await page.goto(`/progetti/${project.id}/sessioni/${planned?.id}`);
  await expect(page.getByTestId("row-AA-05")).toHaveAttribute("data-outcome", "NON_APPLICABILE");
  await page.goto(`/progetti/${project.id}/sessioni/${session.id}`);
  await expect(page.getByTestId("row-AA-05")).toHaveAttribute("data-outcome", "CONFORME"); // lo storico non cambia
});

test("export Excel dal portafoglio e pagina Debiti & Board accessibile", async ({ page }) => {
  await login(page, "demo.monitoraggio");
  await page.getByRole("navigation").getByRole("link", { name: "Progetti" }).click();
  // il link di export punta all'API (con i filtri) e restituisce un vero file Excel
  const link = page.getByRole("link", { name: "Esporta Excel" });
  await expect(link).toHaveAttribute("download", "");
  const href = (await link.getAttribute("href")) ?? "";
  expect(href).toContain("/projects/export");
  const file = await page.request.get(href);
  expect(file.status()).toBe(200);
  expect(file.headers()["content-type"]).toContain("spreadsheetml");
  expect(file.headers()["content-disposition"]).toMatch(/portafoglio-\d{8}\.xlsx/);
  expect((await file.body()).byteLength).toBeGreaterThan(1000);

  await page.getByRole("navigation").getByRole("link", { name: "Debiti & Board" }).click();
  await expect(
    page.getByTestId("schedule").or(page.getByText("Nessun rientro in programma")),
  ).toBeVisible();
  await expectAccessible(page, "debiti & board · scadenzario");
  await shot(page, "13-scadenzario");
  await page.getByRole("tab", { name: "Decisioni Board" }).click();
  await expect(
    page.getByTestId("board-table").or(page.getByText("Nessuna escalation al Board")),
  ).toBeVisible();
  // il Monitoraggio non può registrare decisioni
  await expect(page.getByRole("button", { name: /Registra la decisione/ })).toHaveCount(0);
});
