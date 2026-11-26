import fs from "node:fs";
import path from "node:path";

import { expect, test } from "@playwright/test";

import { apiGet, expectAccessible, login, shot } from "./helpers";

/**
 * E2E M3 · dati reali: importa dall'interfaccia il vero ControlliSolution_2026.xlsx e verifica sulla
 * dashboard i valori di riferimento della Discovery (IAA banca 65,91%, uffici, trend as-of di M0,
 * DOC-01/DOC-02, copertura). Il file non è versionato (dati reali): senza di esso il test si salta.
 *
 * Isolamento: la dashboard è filtrata sui 4 uffici dell'Excel, quindi i progetti creati dagli altri
 * test non entrano nel perimetro. Data di riferimento fissa (25/11/2026), come il PDF Power BI.
 */
const XLSX = path.resolve("../doc/ControlliSolution_2026.xlsx"); // cwd = frontend/
const AS_OF = "2026-11-25";
const OFFICES = ["Data & BI", "Gestione Canali", "Canali Diretti IT", "Rete di Vendita IT"];

test.skip(
  !fs.existsSync(XLSX),
  "Excel reale assente (doc/ControlliSolution_2026.xlsx non è versionato)",
);

test("import dell'Excel reale e valori di riferimento sulla dashboard", async ({ page }) => {
  // ── Import dall'interfaccia: anteprima, poi applicazione ────────────────
  await login(page, "demo.admin");
  await page.getByRole("navigation").getByRole("link", { name: "Import Excel" }).click();
  await page.locator('input[type="file"]').setInputFiles(XLSX);
  await page.getByLabel("Data di riferimento").fill(AS_OF);
  await page.getByRole("button", { name: "Anteprima" }).click();
  const preview = page.getByTestId("import-preview");
  await expect(preview).toContainText("Progetti nel file");
  await expect(preview.getByText("Progetti nel file").locator("..")).toContainText("15");
  await expect(preview.getByText("Nuovi", { exact: true }).locator("..")).toContainText("15");
  await shot(page, "20-import-reale-anteprima");
  await page.getByRole("button", { name: "Applica import…" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Applica import" }).click();
  await expect(page.getByTestId("batch-APPLIED").first()).toContainText(
    "ControlliSolution_2026.xlsx",
    { timeout: 120_000 },
  ); // simulazione + applicazione di 450 esiti

  // ── Dashboard sui 4 uffici dell'Excel, al 25/11/2026 ────────────────────
  const offices = await apiGet<{ id: string; name: string }[]>(
    page,
    "/registry/offices?active=true",
  );
  const ids = OFFICES.map((name) => offices.find((o) => o.name === name)?.id).filter(Boolean);
  expect(ids).toHaveLength(4);
  await page.goto(`/?as_of=${AS_OF}&office=${ids.join(",")}`);

  // IAA banca e variazione
  await expect(page.getByTestId("tile-iaa-value")).toHaveText("65,91%");
  await expect(page.getByTestId("tile-projects-value")).toHaveText("15");
  // Dal redesign v1.1 ponderato e completezza sono due voci di una lista in secondo piano
  // (etichetta e valore in elementi distinti): si verificano i valori, non la frase.
  await expect(page.getByTestId("tile-iaa")).toContainText("67,35%");
  await expect(page.getByTestId("tile-iaa")).toContainText("75%");

  // A2: bloccanti aperti = Non conformi + Da revisionare
  await expect(page.getByTestId("tile-blocking-value")).toHaveText("33");
  await expect(page.getByTestId("tile-blocking")).toContainText(
    "di cui 2 non conformi · 31 da revisionare · 9 progetti",
  );

  // A3: 0 a rischio, ma 15/15 senza go-live ben visibile
  await expect(page.getByTestId("tile-risk-value")).toHaveText("0");
  await expect(page.getByTestId("tile-risk")).toContainText("15 arancioni");
  await expect(page.getByTestId("golive-alert")).toContainText(
    "15 di 15 progetti senza data di go-live",
  );

  // copertura 14/15 e 12 progetti senza prossima verifica
  await expect(page.getByTestId("tile-coverage-value")).toHaveText("93,3%");
  await expect(page.getByTestId("tile-coverage")).toContainText(
    "14 su 15 · soglia 45 gg · 12 senza prossima verifica",
  );
  await expect(page.getByTestId("tile-debts-value")).toHaveText("1");
  await shot(page, "21-dashboard-reale-tile");

  // IAA per ufficio come Power BI
  const bars = page.getByTestId("bars-office");
  await expect(bars.getByTestId("bars-office-Data & BI")).toHaveText("76,13%");
  await expect(bars.getByTestId("bars-office-Gestione Canali")).toHaveText("72,62%");
  await expect(bars.getByTestId("bars-office-Canali Diretti IT")).toHaveText("66,67%");
  await expect(bars.getByTestId("bars-office-Rete di Vendita IT")).toHaveText("53,33%");

  // A5: DOC-01 e DOC-02 sugli applicabili, con lo split NC / DR (non «11 non conformi»)
  await expect(page.getByTestId("critical-DOC-01-count")).toHaveText("11 su 12");
  const doc01 = page.getByTestId("critical-DOC-01");
  await expect(doc01).toContainText("4 non conformi");
  await expect(doc01).toContainText("7 da revisionare");
  await expect(doc01).toContainText("3 N.A.");
  await expect(doc01).toContainText("15 progetti");
  await expect(page.getByTestId("critical-DOC-02-count")).toHaveText("10 su 12");
  await expect(page.getByTestId("critical-DOC-02")).toContainText("4 non conformi");
  await expect(page.getByTestId("critical-DOC-02")).toContainText("6 da revisionare");

  // A4: aging solo da Non conforme
  await expect(page.getByTestId("aging-open")).toHaveText("12");
  await expect(page.getByTestId("aging-closed")).toHaveText("2");
  await expect(page.getByTestId("aging-mean")).toHaveText("86,2");
  await expect(page.getByTestId("aging-median")).toHaveText("68,0");

  // trend as-of: i valori di M0, senza crolli
  await page.getByRole("button", { name: "Mostra la tabella dei dati" }).click();
  const trend = page.getByTestId("trend-table");
  const row = (date: string) => trend.getByRole("row", { name: new RegExp(`^${date}`) });
  await expect(row("31/05/2026")).toContainText("66,67%");
  await expect(row("30/09/2026")).toContainText("64,00%");
  await expect(row("30/09/2026")).toContainText("5"); // progetti avviati
  await expect(row("31/10/2026")).toContainText("64,09%");
  await expect(row("25/11/2026")).toContainText("65,91%");
  await expect(row("25/11/2026")).toContainText("15");

  // ranking e heatmap su 15 progetti; il peggiore è un progetto non ancora valutato (IAA 6,67%)
  const rows = page.getByTestId("ranking").getByRole("row");
  await expect(rows).toHaveCount(16);
  await expect(rows.nth(1)).toContainText("6,67%");
  await expect(page.getByTestId("heatmap").getByRole("columnheader")).toHaveCount(16); // «Controllo» + 15 progetti
  await shot(page, "22-dashboard-reale-sezioni");
  await expectAccessible(page, "dashboard · dati reali");

  // al 30/9 sono avviati solo 5 progetti: l'IAA è quello di M0 (64,00%)
  await page.goto(`/?as_of=2026-09-30&office=${ids.join(",")}`);
  await expect(page.getByTestId("tile-iaa-value")).toHaveText("64,00%");
  const started = page.getByTestId("ranking").getByRole("row").filter({ hasNotText: "n.d." });
  expect(await started.count()).toBeGreaterThanOrEqual(6); // intestazione + 5 progetti con IAA
});
