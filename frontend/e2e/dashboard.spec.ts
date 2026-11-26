import { expect, test } from "@playwright/test";

import {
  apiSend,
  exactLabel,
  executeViaApi,
  expectAccessible,
  login,
  seedProject,
  shot,
} from "./helpers";

/**
 * E2E M3 · dashboard KPI. I dati sono isolati da un ufficio dedicato e dal filtro `office`, così i
 * valori non dipendono dagli altri test che condividono il DB.
 *
 * 3 progetti: Alfa 100% · Beta 13/15 (AA-02, AA-04 «Da revisionare») · Gamma 13/15 (AA-03, PRE-01 DR)
 * → IAA banca 91,11%; BLOCCANTI aperti 3 (0 NC, 3 DR) su 2 progetti; 0 rossi, 2 arancioni, 1 verde;
 * 3 progetti su 3 senza go-live.
 */
let office = "";
const codes: Record<string, string> = {};

test.describe.configure({ mode: "serial" });

test.beforeAll(async ({ browser }) => {
  const page = await browser.newPage({ baseURL: "http://localhost:8181", locale: "it-IT" });
  await login(page, "demo.lead");
  const created = await apiSend<{ id: string }>(page, "post", "/registry/offices", {
    name: "Ufficio KPI E2E",
    kind: "INTERNO",
  });
  office = created.id;
  for (const [name, overrides] of [
    ["KPI Alfa", {}],
    ["KPI Beta", { "AA-02": "DA_REVISIONARE", "AA-04": "DA_REVISIONARE" }],
    ["KPI Gamma", { "AA-03": "DA_REVISIONARE", "PRE-01": "DA_REVISIONARE" }],
  ] as [string, Record<string, string>][]) {
    const { project, session } = await seedProject(page, name, overrides, office);
    await executeViaApi(page, session.id);
    codes[name] = project.code;
  }
  await page.close();
});

test("dashboard: tile, go-live mancante in evidenza e drill-down", async ({ page }) => {
  await login(page, "demo.monitoraggio");
  await page.goto(`/?office=${office}`);
  await expect(page.getByTestId("tile-iaa-value")).toHaveText("91,11%");
  await expect(page.getByTestId("tile-projects-value")).toHaveText("3");
  await expect(page.getByTestId("tile-blocking-value")).toHaveText("3");
  await expect(page.getByTestId("tile-blocking")).toContainText(
    "di cui 0 non conformi · 3 da revisionare · 2 progetti",
  );
  await expect(page.getByTestId("tile-risk-value")).toHaveText("0");
  await expect(page.getByTestId("tile-risk")).toContainText("2 arancioni · 1 verdi");
  // A3: «0 a rischio» non nasconde che nessun progetto ha il go-live
  await expect(page.getByTestId("golive-alert")).toContainText(
    "3 di 3 progetti senza data di go-live",
  );
  await expect(page.getByTestId("tile-coverage-value")).toHaveText("100,0%");
  await shot(page, "15-dashboard-tile");

  // drill-down: i bloccanti aperti, con progetto e controllo
  await page.getByRole("button", { name: "Dettaglio: BLOCCANTI aperti" }).click();
  const drill = page.getByTestId("drill-blocking");
  await expect(drill.getByRole("row")).toHaveCount(4); // intestazione + 3
  await expect(drill).toContainText("AA-02");
  await expect(drill).toContainText("PRE-01");
  await page.getByRole("button", { name: "Dettaglio: A rischio go-live" }).click();
  await expect(page.getByTestId("drill-risk")).toContainText("go-live mancante");
  await expect(page.getByTestId("drill-risk").getByTestId("readiness-ARANCIONE")).toHaveCount(2);
});

test("dashboard: ranking, controlli critici, heatmap e trend", async ({ page }) => {
  await login(page, "demo.monitoraggio");
  await page.goto(`/?office=${office}`);
  const rows = page.getByTestId("ranking").getByRole("row");
  await expect(rows).toHaveCount(4); // intestazione + 3, dal peggiore
  await expect(rows.nth(3)).toContainText("KPI Alfa");
  await expect(rows.nth(3)).toContainText("100,00%");
  await expect(rows.nth(1)).toContainText("86,67%");

  // A5: criticità su applicabili, con lo split NC / DR (qui solo DR)
  const aa03 = page.getByTestId("critical-AA-03");
  await expect(page.getByTestId("critical-AA-03-count")).toHaveText("1 su 3");
  await expect(aa03).toContainText("0 non conformi");
  await expect(aa03).toContainText("1 da revisionare");

  // heatmap: il pannello di dettaglio è in flusso e la cella apre la sessione
  const cell = page.getByTestId(`hm-AA-02-${codes["KPI Beta"]}`);
  await cell.hover();
  await expect(page.getByTestId("heatmap-peek")).toContainText("Da revisionare");
  await expect(page.getByTestId("hint")).toHaveCount(0);
  await expect(cell).toHaveAttribute("data-outcome", "DA_REVISIONARE");

  // trend: un punto per data, lettura in un pannello fisso e tabella equivalente
  await expect(page.getByTestId("trend")).toBeVisible();
  const readout = page.getByTestId("trend-readout");
  await expect(readout).toContainText("IAA banca: 91,11%");
  await page.getByRole("button", { name: "Mostra la tabella dei dati" }).click();
  await expect(page.getByTestId("trend-table")).toContainText("91,11%");
  await shot(page, "16-dashboard-sezioni");
  await page.getByTestId("critical-controls").scrollIntoViewIfNeeded();
  await shot(page, "17-dashboard-critici");
  await page.getByTestId("heatmap").scrollIntoViewIfNeeded();
  await shot(page, "18-dashboard-heatmap");
  await expectAccessible(page, "dashboard");

  await cell.click();
  await expect(page).toHaveURL(/\/progetti\/.+\/sessioni\/.+\?focus=AA-02/);
});

test("dashboard: filtri nell'URL e ricalcolo", async ({ page }) => {
  await login(page, "demo.monitoraggio");
  await page.goto(`/?office=${office}`);
  await expect(page.getByTestId("tile-iaa-value")).toHaveText("91,11%");

  // il filtro Ambito restringe il calcolo: solo i controlli DOCUMENTALI, tutti conformi.
  // Dal redesign v1.1 i filtri di perimetro stanno sotto «Altri filtri» (periodo e data di
  // riferimento restano sempre visibili): va aperto il pannello.
  await page.getByRole("button", { name: /Altri filtri/ }).click();
  await page.getByRole("combobox", { name: "Ambito" }).click();
  await page.getByRole("option", { name: "Documentale" }).click();
  await expect(page).toHaveURL(/scope=DOCUMENTALE/);
  await expect(page.getByTestId("tile-iaa-value")).toHaveText("100,00%");
  await expect(page.getByTestId("tile-blocking-value")).toHaveText("0"); // nessun bloccante tra i documentali

  // «Azzera filtri» toglie tutto, anche l'ufficio: il perimetro torna a includere ogni progetto
  await page.getByRole("button", { name: "Azzera filtri" }).click();
  await expect(page).not.toHaveURL(/scope=/);
  await expect(page).not.toHaveURL(/office=/);
  await expect(page.getByRole("button", { name: "Azzera filtri" })).toBeDisabled();

  // periodo personalizzato e ufficio via interfaccia
  await page.goto(`/?preset=90&office=${office}`);
  await expect(page.getByLabel("Periodo")).toHaveValue("90");
  await expect(page.getByTestId("tile-iaa-value")).toHaveText("91,11%"); // gli indicatori di stato non dipendono dal periodo
  await page.getByLabel("Periodo").selectOption("custom");
  await expect(page.getByLabel("Dal")).toBeVisible();
});

test("parametri KPI: modifica Admin, effetto sul cruscotto e ripristino", async ({ page }) => {
  await login(page, "demo.admin");
  await page.getByRole("navigation").getByRole("link", { name: "Amministrazione" }).click();
  const panel = page.getByTestId("kpi-settings");
  const coverage = panel.getByLabel(exactLabel("Finestra di copertura"));
  await expect(coverage).toHaveValue("45");
  await expect(panel).toContainText("ricalcola retroattivamente");
  await expectAccessible(page, "amministrazione · parametri KPI");

  await coverage.fill("0");
  await expect(panel.getByText("Valore tra 1 e 365.")).toBeVisible();
  await expect(panel.getByRole("button", { name: "Salva parametri" })).toBeDisabled();
  await coverage.fill("7");
  await panel.getByRole("button", { name: "Salva parametri" }).click();
  await expect(page.getByTestId("kpi-settings-effect")).toContainText("Parametri salvati");
  await shot(page, "19-parametri-kpi");

  await page.goto(`/?office=${office}`);
  await expect(page.getByTestId("tile-coverage")).toContainText("soglia 7 gg");

  // ripristino del default, così gli altri test non risentono del cambio
  await page.goto("/amministrazione");
  await panel.getByLabel(exactLabel("Finestra di copertura")).fill("45");
  await panel.getByRole("button", { name: "Salva parametri" }).click();
  await expect(page.getByTestId("kpi-settings-effect")).toBeVisible();
  await page.goto(`/?office=${office}`);
  await expect(page.getByTestId("tile-coverage")).toContainText("soglia 45 gg");
});
