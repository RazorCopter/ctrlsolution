import { expect, test, type Page } from "@playwright/test";

import { apiSend, executeViaApi, expectAccessible, login, romeDate, seedProject } from "./helpers";

/**
 * E2E M4 · Report PDF (generazione da Panoramica e da progetto, pagina /report,
 * filtri, dettaglio integrità, nuovo rendering dallo snapshot e download verificato).
 */
let office = "";
let projectId = "";
let projectCode = "";

test.describe.configure({ mode: "serial" });

async function expectPdfDownload(page: Page, linkName: string, expectedNamePart: string) {
  const link = page.getByRole("link", { name: linkName }).first();
  await expect(link).toHaveAttribute("download", "");
  const href = (await link.getAttribute("href")) ?? "";
  expect(href).toMatch(/\/api\/v1\/reports\/[0-9a-f-]+\/download$/i);
  const response = await page.request.get(href);
  expect(response.status()).toBe(200);
  expect(response.headers()["content-type"]).toBe("application/pdf");
  expect(response.headers()["content-disposition"]).toContain(expectedNamePart);
  expect(response.headers()["x-content-type-options"]).toBe("nosniff");
  const body = await response.body();
  expect(body.subarray(0, 4).toString("ascii")).toBe("%PDF");
  expect(body.byteLength).toBeGreaterThan(10_000);
}

test.beforeAll(async ({ browser }) => {
  const page = await browser.newPage({ baseURL: "http://localhost:8181", locale: "it-IT" });
  await login(page, "demo.lead");
  const created = await apiSend<{ id: string }>(page, "post", "/registry/offices", {
    name: "Ufficio Report E2E",
    kind: "INTERNO",
  });
  office = created.id;
  const { project, session } = await seedProject(
    page,
    "Report Alfa",
    { "AA-02": "DA_REVISIONARE" },
    office,
  );
  await executeViaApi(page, session.id);
  projectId = project.id;
  projectCode = project.code;
  await page.close();
});

test("report di portafoglio dalla Panoramica con filtri attivi e download verificato", async ({
  page,
}) => {
  await login(page, "demo.monitoraggio");
  await page.goto(`/?office=${office}`);
  await expect(page.getByTestId("tile-projects-value")).toHaveText("1");

  await page.getByRole("button", { name: "Genera report PDF" }).click();
  const dialog = page.getByRole("dialog", { name: "Report di portafoglio" });
  await expect(dialog).toBeVisible();
  await expect(dialog.getByTestId("report-summary")).toContainText("Ufficio Report E2E");
  await expect(
    dialog.getByRole("checkbox", { name: /Includi schede progetto in Appendice A/ }),
  ).toBeChecked();
  await expectAccessible(page, "dialog report portafoglio");

  await dialog.getByRole("button", { name: "Genera PDF" }).click();
  await expect(dialog.getByTestId("report-ready")).toBeVisible({ timeout: 30_000 });
  await expect(dialog.getByTestId("report-ready")).toContainText("Report di portafoglio al");
  await expectPdfDownload(
    page,
    "Scarica PDF",
    `Portfolio_ControlliSolution_${romeDate(0).iso}.pdf`,
  );

  await dialog.getByRole("button", { name: "Chiudi" }).click();
  await expect(dialog).toBeHidden();
});

test("scheda progetto PDF dalla pagina del progetto", async ({ page }) => {
  await login(page, "demo.architect");
  await page.goto(`/progetti/${projectId}`);
  await expect(page.getByRole("heading", { name: /Report Alfa/ })).toBeVisible();

  await page.getByRole("button", { name: "Genera scheda PDF" }).click();
  const dialog = page.getByRole("dialog", { name: "Scheda progetto" });
  await expect(dialog).toBeVisible();
  await expect(dialog.getByTestId("report-summary")).toContainText(projectCode);

  await dialog.getByRole("button", { name: "Genera PDF" }).click();
  await expect(dialog.getByTestId("report-ready")).toBeVisible({ timeout: 30_000 });
  await expect(dialog.getByTestId("report-ready")).toContainText(`Scheda ${projectCode}`);
  await expectPdfDownload(page, "Scarica PDF", `${projectCode}_ReportAlfa_${romeDate(0).iso}.pdf`);
});

test("pagina Report: elenco, filtri, dettaglio integrità, nuovo rendering e download", async ({
  page,
}) => {
  await login(page, "demo.lead");
  await page.getByRole("navigation").getByRole("link", { name: "Report" }).click();
  await expect(page).toHaveURL(/\/report$/);

  const table = page.getByTestId("reports-table");
  await expect(table).toBeVisible();
  const rows = table.getByTestId("report-row");
  await expect(rows).toHaveCount(2);
  await expect(rows.first()).toHaveAttribute("data-status", "READY");
  await expectAccessible(page, "pagina report");

  // Filtro per tipo
  await page.getByLabel("Tipo").selectOption("project");
  await expect(rows).toHaveCount(1);
  await expect(rows.first()).toContainText(projectCode);
  await page.getByRole("button", { name: "Azzera filtri" }).click();
  await expect(rows).toHaveCount(2);

  // Dettaglio e verifica integrità
  const firstRow = rows.first();
  await firstRow.getByRole("button", { name: /Dettagli/ }).click();
  const details = page.getByRole("dialog", { name: "Dettagli del report" });
  await expect(details).toBeVisible();
  await expect(details.getByTestId("payload-intact")).toContainText("Snapshot integro");
  await expect(details.getByTestId("file-intact")).toContainText("File verificato");
  await expect(details.getByTestId("report-files").locator("tbody tr")).toHaveCount(1);
  await details.getByRole("button", { name: "Chiudi" }).click();
  await expect(details).toBeHidden();

  // Nuovo rendering dallo snapshot esistente
  await firstRow.getByRole("button", { name: /Renderizza di nuovo/ }).click();
  await expect(firstRow).toContainText("✓ Nuovo PDF generato.", { timeout: 30_000 });
  await expect(firstRow).toContainText("2 rendering");

  // Download diretto dalla riga
  await expectPdfDownload(page, "Scarica", `${projectCode}_ReportAlfa_${romeDate(0).iso}.pdf`);
});
