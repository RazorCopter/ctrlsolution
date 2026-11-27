import path from "node:path";

import { expect, test, type Page } from "@playwright/test";

import { apiGet, apiSend, executeViaApi, login, seedProject } from "./helpers";

/**
 * Evidenze visive del redesign v1.1 (non un test di regressione: non asserisce valori).
 *
 * Dati **sintetici e anonimi** creati da questo spec (nomi di fantasia astronomici, nessun
 * progetto o persona reale, nessuna credenziale nelle immagini oltre agli utenti demo).
 * Si esegue con `SHOT_OUT=<cartella> npx playwright test shots.spec.ts`.
 */

const OUT = path.resolve(process.env.SHOT_OUT ?? "../docs/evidence/v1.1/after");

const DESKTOP = { width: 1600, height: 1000 };
const LAPTOP = { width: 1366, height: 768 };
const MOBILE = { width: 390, height: 844 };

/**
 * Il tema vive in localStorage (`ag.theme`) e come attributo su <html>. La callback gira nel
 * browser, ma il tsconfig degli E2E non include il lib DOM (per scelta: i test parlano con
 * Playwright, non col DOM): i due globali servono tipizzati qui, localmente.
 */
async function setTheme(page: Page, theme: "dark" | "light") {
  await page.evaluate((value) => {
    const browser = globalThis as unknown as {
      localStorage: { setItem(key: string, value: string): void };
      document: { documentElement: { setAttribute(name: string, value: string): void } };
    };
    browser.localStorage.setItem("ag.theme", value);
    browser.document.documentElement.setAttribute("data-theme", value);
  }, theme);
}

async function shoot(page: Page, name: string) {
  // Le animazioni di ingresso sono brevi: un frame di quiete evita catture a metà transizione.
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(OUT, `${name}.png`), fullPage: false });
}

let office = "";

/**
 * Il PATCH di un progetto esige il lock ottimistico: si passa `expected_version` nel payload
 * (alternativa ammessa all'intestazione `If-Match`, vedi `api/concurrency.py`), letta da una GET
 * fresca perché l'esecuzione della sessione incrementa la versione.
 */
async function setGolive(page: Page, projectId: string, iso: string) {
  const fresh = await apiGet<{ version: number }>(page, `/projects/${projectId}`);
  await apiSend(page, "patch", `/projects/${projectId}`, {
    golive_planned_date: iso,
    expected_version: fresh.version,
  });
}

test.describe.configure({ mode: "serial" });

test.beforeAll(async ({ browser }) => {
  const page = await browser.newPage({ baseURL: "http://localhost:8181", locale: "it-IT" });
  await login(page, "demo.lead");

  /*
   * Guardrail. Queste immagini finiscono in un repository pubblico, quindi vanno catturate su
   * un database che non contiene l'Excel reale: nomi di progetto, uffici e persone sono dati
   * veri. Eseguire questo spec dentro la suite completa non basta — `real-data.spec.ts` gira
   * prima (ordine alfabetico) e popola il database, e `seedProject` assegna come PM la prima
   * persona in anagrafica, che a quel punto è una persona reale. È già accaduto.
   * Qui si fallisce subito, invece di pubblicare dati reali senza accorgersene.
   */
  const existing = await apiGet<{ results?: unknown[] } | unknown[]>(page, "/projects");
  const count = Array.isArray(existing) ? existing.length : (existing.results?.length ?? 0);
  expect(
    count,
    "Le evidenze vanno catturate su un database pulito: esegui soltanto " +
      "`npx playwright test shots.spec.ts`, mai dentro la suite completa (l'import reale " +
      "popolerebbe il database con dati veri).",
  ).toBe(0);

  const created = await apiSend<{ id: string }>(page, "post", "/registry/offices", {
    name: "Ufficio Evidenze v1.1",
    kind: "INTERNO",
  });
  office = created.id;

  /**
   * Portafoglio sintetico: conformi e «Da revisionare», con e senza go-live. Nessun
   * `NON_CONFORME`: R4 esige governance (debito o escalation Board) prima di poter eseguire la
   * sessione, e si registra dall'interfaccia — fuori dallo scopo di questo harness di evidenze.
   * Conseguenza dichiarata: nelle immagini i bloccanti sono tutti «Da revisionare».
   */
  const portfolio: [string, Record<string, string>, number | null][] = [
    ["Orione Core Banking", {}, 40],
    ["Vega Portale Clienti", { "AA-02": "DA_REVISIONARE" }, 20],
    ["Lyra Data Platform", { "AA-03": "DA_REVISIONARE", "PRE-01": "DA_REVISIONARE" }, null],
    ["Altair Mobile App", { "AA-04": "DA_REVISIONARE", "AA-02": "DA_REVISIONARE" }, 95],
    ["Sirio Pagamenti", {}, null],
    ["Rigel Antiriciclaggio", { "PRE-01": "DA_REVISIONARE" }, 60],
  ];
  for (const [name, overrides, goliveInDays] of portfolio) {
    const { project, session } = await seedProject(page, name, overrides, office);
    await executeViaApi(page, session.id);
    if (goliveInDays !== null) {
      const golive = new Date(Date.now() + goliveInDays * 86_400_000).toISOString().slice(0, 10);
      await setGolive(page, project.id, golive);
    }
  }
  await page.close();
});

test("evidenze: login nei due temi", async ({ page }) => {
  await page.setViewportSize(DESKTOP);
  await page.goto("/");
  await setTheme(page, "dark");
  await page.reload();
  await expect(page.getByRole("button", { name: "Accedi" })).toBeVisible();
  await shoot(page, "login-desktop-dark");

  await setTheme(page, "light");
  await page.reload();
  await expect(page.getByRole("button", { name: "Accedi" })).toBeVisible();
  await shoot(page, "login-desktop-light");

  await page.setViewportSize(MOBILE);
  await page.reload();
  await expect(page.getByRole("button", { name: "Accedi" })).toBeVisible();
  await shoot(page, "login-mobile-light");
});

test("evidenze: panoramica, progetti, dettaglio", async ({ page }) => {
  await page.setViewportSize(DESKTOP);
  await login(page, "demo.lead");
  const scoped = `/?office=${office}`;

  await setTheme(page, "dark");
  await page.goto(scoped);
  await expect(page.getByTestId("tile-iaa")).toBeVisible();
  await shoot(page, "panoramica-desktop-dark");

  await setTheme(page, "light");
  await page.goto(scoped);
  await expect(page.getByTestId("tile-iaa")).toBeVisible();
  await shoot(page, "panoramica-desktop-light");

  await page.setViewportSize(LAPTOP);
  await page.goto(scoped);
  await expect(page.getByTestId("tile-iaa")).toBeVisible();
  await shoot(page, "panoramica-laptop-light");

  await page.setViewportSize(MOBILE);
  await page.goto(scoped);
  await expect(page.getByTestId("tile-iaa")).toBeVisible();
  await shoot(page, "panoramica-mobile-light");

  // Lista progetti e dettaglio. La ricerca è filtrata sull'ufficio sintetico: anche se il
  // database contenesse altri progetti, la schermata non può mostrarli (vedi il guardrail
  // in `beforeAll`: queste immagini sono pubbliche).
  await page.setViewportSize(DESKTOP);
  await setTheme(page, "dark");
  await page.goto("/progetti");
  await expect(page.getByRole("heading", { name: /Progetti/ })).toBeVisible();
  await page.getByRole("searchbox", { name: "Cerca un progetto" }).fill("Ufficio Evidenze");
  await expect(page.getByRole("row").filter({ hasText: "Orione Core Banking" })).toBeVisible();
  await shoot(page, "progetti-desktop-dark");

  // Le righe della lista navigano con `onRowClick`, non con un link: si clicca la cella.
  await page.getByRole("row").filter({ hasText: "Orione Core Banking" }).first().click();
  await expect(page.getByRole("heading", { name: /Orione Core Banking/ })).toBeVisible();
  await shoot(page, "progetto-dettaglio-desktop-dark");

  await setTheme(page, "light");
  await page.reload();
  await expect(page.getByRole("heading", { name: /Orione Core Banking/ })).toBeVisible();
  await shoot(page, "progetto-dettaglio-desktop-light");
});

test("evidenze: amministrazione e report", async ({ page }) => {
  await page.setViewportSize(DESKTOP);
  await login(page, "demo.admin");

  await setTheme(page, "dark");
  await page.goto("/amministrazione");
  await expect(page.getByTestId("database-backup-panel")).toBeVisible();
  await shoot(page, "amministrazione-desktop-dark");

  await setTheme(page, "light");
  await page.goto("/amministrazione");
  await expect(page.getByTestId("database-backup-panel")).toBeVisible();
  await shoot(page, "amministrazione-desktop-light");

  await setTheme(page, "dark");
  await page.goto("/report");
  await expect(page.getByRole("heading", { name: /Report/ })).toBeVisible();
  await shoot(page, "report-desktop-dark");
});
