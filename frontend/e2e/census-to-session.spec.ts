import path from "node:path";

import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

/**
 * E2E M2a: censimento (wizard) → prima sessione eseguita → sessione successiva con copia-avanti,
 * matrice e tooltip che non coprono il contenuto. Gira su un backend reale e un DB dedicato
 * (vedi playwright.config.ts). `E2E_SCREENSHOTS=1` salva le schermate in docs/evidence/m2a/.
 */

const PASSWORD = "ArchGate-Demo-2026!";
const SHOTS = process.env.E2E_SCREENSHOTS === "1";
const SHOT_DIR = path.resolve("../docs/evidence/m2a"); // cwd = frontend/;

/** Data di calendario di Roma (il browser gira in Europe/Rome) + N giorni, in ISO e it-IT. */
function romeDate(offsetDays: number): { iso: string; it: string } {
  const now = new Date(Date.now() + offsetDays * 86_400_000);
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Europe/Rome",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(now); // 2026-11-25
  const [y, m, d] = parts.split("-");
  return { iso: parts, it: `${d}/${m}/${y}` };
}

/** Etichetta esatta, tollerando l'asterisco dei campi obbligatori (escluso dal nome accessibile). */
function exactLabel(text: string): RegExp {
  return new RegExp(`^${text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\s*\\*?$`);
}

/** Accessibilità (WCAG 2 A/AA): nessuna violazione seria o critica sulla schermata corrente. */
async function expectAccessible(page: Page, where: string) {
  const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze();
  const serious = results.violations
    .filter((v) => v.impact === "serious" || v.impact === "critical")
    .map(
      (v) =>
        `${v.id}: ${v.nodes
          .map((n) => n.target.join(" "))
          .slice(0, 3)
          .join(" | ")}`,
    );
  expect(serious, `violazioni di accessibilità in «${where}»`).toEqual([]);
}

async function shot(page: Page, name: string) {
  if (SHOTS) await page.screenshot({ path: path.join(SHOT_DIR, `${name}.png`), fullPage: false });
}

async function login(page: Page, username: string) {
  await page.goto("/");
  await page.getByLabel("Nome utente").fill(username);
  await page.getByLabel(exactLabel("Password")).fill(PASSWORD);
  await page.getByRole("button", { name: "Accedi" }).click();
  await expect(page.getByRole("button", { name: "Menu account" })).toBeVisible();
}

async function pickOption(page: Page, combobox: string, query: string, option: string) {
  const input = page.getByRole("combobox", { name: combobox, exact: true });
  await input.click();
  await input.fill(query);
  await page.getByRole("option", { name: option }).click();
}

test("censimento → sessione eseguita → copia-avanti, matrice e tooltip", async ({ page }) => {
  const firstCheck = romeDate(14);
  const nextCheck = romeDate(45);
  const projectName = "Progetto E2E Aderenza";

  await login(page, "demo.architect");

  // ── Wizard di censimento ────────────────────────────────────────────────
  await page.getByRole("navigation").getByRole("link", { name: "Progetti" }).click();
  await page.getByRole("link", { name: "Nuovo progetto" }).click();
  await expect(page.getByRole("heading", { name: "Nuovo progetto" })).toBeVisible();

  // passo 1: la validazione blocca il passo vuoto
  await page.getByRole("button", { name: "Avanti" }).click();
  await expect(page.getByText("Il nome del progetto è obbligatorio.")).toBeVisible();
  await page.getByLabel(exactLabel("Nome progetto")).fill(projectName);
  await page.getByLabel(exactLabel("Descrizione")).fill("Censimento creato dal test end-to-end.");
  await page.getByRole("button", { name: "Avanti" }).click();

  // passo 2: Ufficio Change con ricerca, PM, owner (fissato su chi censisce)
  await expect(
    page.getByRole("combobox", { name: "Architetto responsabile", exact: true }),
  ).toHaveValue("Demo Architect");
  await page.getByRole("button", { name: "Avanti" }).click();
  await expect(page.getByText("Seleziona l'Ufficio Change.")).toBeVisible();
  await pickOption(page, "Ufficio Change", "canali", "Ufficio E2E Canali Digitali");
  await pickOption(page, "Project Manager", "paola", "Paola E2E");
  await expectAccessible(page, "wizard · organizzazione");
  await shot(page, "01-wizard-organizzazione");
  await page.getByRole("button", { name: "Avanti" }).click();

  // passo 3: R3, la prima verifica è obbligatoria
  await page.getByRole("button", { name: "Avanti" }).click();
  await expect(page.getByText("La data della prima verifica è obbligatoria.")).toBeVisible();
  await page.getByLabel(exactLabel("Data della prima verifica")).fill(firstCheck.iso);
  await page.getByRole("button", { name: "Avanti" }).click();

  // passo 4: R7, NA richiede un motivo
  await page.getByRole("checkbox", { name: "RES-02 applicabile" }).uncheck();
  await page.getByRole("button", { name: "Avanti" }).click();
  await expect(page.getByText("Indica il motivo per ogni controllo non applicabile")).toBeVisible();
  await page
    .getByLabel(exactLabel("Motivo della non applicabilità di RES-02"))
    .fill("Nessun test di carico richiesto da ITTM.");
  await expectAccessible(page, "wizard · catalogo");
  await shot(page, "02-wizard-catalogo");
  await page.getByRole("button", { name: "Avanti" }).click();

  // passo 5: riepilogo e creazione
  await expect(page.getByTestId("summary-first-verification")).toHaveText(firstCheck.it);
  await expect(page.getByText("Nessun test di carico richiesto da ITTM.")).toBeVisible();
  await shot(page, "03-wizard-riepilogo");
  await page.getByRole("button", { name: "Crea progetto" }).click();

  // ── Dettaglio progetto ──────────────────────────────────────────────────
  await expect(page.getByRole("heading", { level: 1, name: projectName })).toBeVisible();
  await expect(page.getByTestId("flash")).toContainText("censito");
  await expect(page.getByTestId("managed-badge")).toBeVisible();
  const next = page.getByTestId("next-verification").first();
  await expect(next).toHaveAttribute("data-state", "OK");
  await expect(next).toContainText(firstCheck.it);
  await expectAccessible(page, "dettaglio · panoramica");
  await shot(page, "04-dettaglio-panoramica");

  await page.getByRole("tab", { name: "Sessioni" }).click();
  await expect(page.getByTestId("session-1")).toHaveAttribute("data-status", "PIANIFICATA");
  await page.getByRole("link", { name: "Esegui la sessione 1" }).click();

  // ── Esecuzione della sessione #1 ────────────────────────────────────────
  await expect(page.getByRole("heading", { name: /Sessione #1/ })).toBeVisible();
  await expect(page.getByTestId("row-RES-02")).toHaveAttribute("data-outcome", "NON_APPLICABILE");
  for (const code of ["AA-01", "AA-03", "AA-04"]) {
    await page
      .getByTestId(`row-${code}`)
      .getByRole("radio", { name: "Conforme", exact: true })
      .click();
  }
  const nonConforming = page.getByTestId("row-AA-02");
  await nonConforming.getByRole("radio", { name: "Non conforme", exact: true }).click();
  await nonConforming.getByRole("button", { name: /Nota, owner, evidenze/ }).click();
  await nonConforming
    .getByRole("textbox", { name: /Nota/ })
    .fill("Pattern non rispettato nel flusso di integrazione.");

  // R4: un bloccante non conforme richiede l'escalation al Board prima di eseguire
  await expect(page.getByTestId("r4-missing")).toHaveText("1");
  await nonConforming.getByRole("button", { name: "Escalation Board" }).click();
  await expect(nonConforming.getByTestId("governance-AA-02")).toContainText("In attesa");
  await expect(page.getByTestId("r4-missing")).toHaveText("0");

  // evidenza come link
  await nonConforming.getByRole("button", { name: "Aggiungi link" }).click();
  await nonConforming.getByLabel(exactLabel("Titolo")).fill("Verbale incontro architetti");
  await nonConforming
    .getByLabel(exactLabel("Indirizzo (http/https)"))
    .fill("https://example.org/verbale/1");
  await nonConforming.getByRole("button", { name: "Salva link" }).click();
  await expect(
    nonConforming.getByRole("link", { name: "Verbale incontro architetti" }),
  ).toBeVisible();
  // evidenza come file
  await nonConforming.getByRole("button", { name: "Carica file" }).click();
  await nonConforming.getByLabel(exactLabel("Titolo")).fill("Minuta della riunione");
  await nonConforming.locator('input[type="file"]').setInputFiles({
    name: "minuta.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("Minuta di prova"),
  });
  await nonConforming.getByRole("button", { name: "Carica", exact: true }).click();
  await expect(nonConforming.getByRole("link", { name: "Minuta della riunione" })).toBeVisible();

  // IAA live: 3 conformi su 14 applicabili (RES-02 non applicabile) = 21,4%
  await expect(page.getByTestId("live-iaa")).toHaveText("21,4%");
  // bloccanti non Conformi/NA: AA-02 (NC) + PRE-01, PRE-02, PRE-04, PRE-05, RES-01 (da revisionare)
  await expect(page.getByTestId("blocking-open")).toHaveText("6");
  await expectAccessible(page, "sessione · compilazione");
  await shot(page, "05-sessione-compilata");

  await page.getByRole("button", { name: "Salva bozza" }).click();
  await expect(page.getByTestId("unsaved")).toHaveCount(0);

  // R3 + R1: la conferma esige la prossima verifica
  await page.getByRole("button", { name: "Conferma sessione" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByText(/ancora «Da revisionare»/)).toBeVisible();
  await dialog.getByRole("button", { name: "Segna come eseguita" }).click();
  await expect(dialog.getByText("La prossima verifica è obbligatoria (R3).")).toBeVisible();
  await dialog.getByLabel(exactLabel("Prossima verifica")).fill(nextCheck.iso);
  await shot(page, "06-conferma-sessione");
  await dialog.getByRole("button", { name: "Segna come eseguita" }).click();

  // ── Sessione eseguita + successiva pianificata ──────────────────────────
  await expect(page).toHaveURL(/tab=sessioni/);
  await expect(page.getByTestId("flash")).toContainText("Sessione #1 eseguita");
  await expect(page.getByTestId("session-1")).toHaveAttribute("data-status", "ESEGUITA");
  await expect(page.getByTestId("session-2")).toHaveAttribute("data-status", "PIANIFICATA");
  await expect(page.getByTestId("session-2")).toContainText(nextCheck.it);
  await expect(page.getByTestId("session-1")).toContainText("21,4%");
  await expectAccessible(page, "dettaglio · sessioni");
  await shot(page, "07-sessioni");

  // ── Sessione #2: copia-avanti e diff ────────────────────────────────────
  await page.getByRole("link", { name: "Esegui la sessione 2" }).click();
  const row = page.getByTestId("row-AA-02");
  await expect(row).toHaveAttribute("data-outcome", "NON_CONFORME"); // copiato dalla #1
  await expect(row).toContainText("Prec.:");
  await expect(row.getByTestId("changed-marker")).toHaveCount(0);
  await expect(page.getByTestId("changed-count")).toHaveText("0");
  await row.getByRole("radio", { name: "Conforme", exact: true }).click();
  await expect(row.getByTestId("changed-marker")).toBeVisible();
  await expect(page.getByTestId("changed-count")).toHaveText("1");
  await expect(page.getByTestId("live-iaa")).toHaveText("28,6%"); // 4 su 14
  await page.getByRole("button", { name: "Salva bozza" }).click();
  await expect(page.getByTestId("unsaved")).toHaveCount(0);
  await shot(page, "08-sessione2-diff");

  // la bozza è persistita sul server
  await page.reload();
  await expect(page.getByTestId("row-AA-02")).toHaveAttribute("data-outcome", "CONFORME");
  await expect(page.getByTestId("row-AA-02").getByTestId("changed-marker")).toBeVisible();

  // ── Matrice e tooltip ───────────────────────────────────────────────────
  await page.getByRole("link", { name: /SOL-\d{4}-\d{3}/ }).click();
  await page.getByRole("tab", { name: "Matrice" }).click();
  await expect(page.getByTestId("cell-AA-02-1")).toHaveAttribute("data-outcome", "NON_CONFORME");
  await expect(page.getByTestId("cell-AA-02-2")).toHaveAttribute("data-outcome", "CONFORME");
  await expect(page.getByTestId("cell-RES-02-1")).toHaveAttribute(
    "data-outcome",
    "NON_APPLICABILE",
  );

  // la nota di una cella si legge in un pannello in flusso, non in un overlay sulle celle vicine
  const cell = page.getByTestId("cell-AA-02-2");
  await cell.hover();
  const peek = page.getByTestId("matrix-peek");
  await expect(peek).toContainText("AA-02");
  await expect(peek).toContainText("Cambiato rispetto alla sessione precedente");
  await expect(page.getByTestId("hint")).toHaveCount(0);
  await page.getByTestId("cell-AA-02-1").hover();
  await expect(peek).toContainText("Pattern non rispettato nel flusso di integrazione.");
  await expectAccessible(page, "dettaglio · matrice");
  await shot(page, "09-matrice-dettaglio-cella");

  // ── Tooltip di aiuto: mai sopra ciò che descrivono ──────────────────────
  await page.getByRole("tab", { name: "Panoramica" }).click();
  const help = page.getByRole("button", { name: "Informazioni su Prossima verifica" });
  await help.hover();
  const hint = page.getByTestId("hint");
  await expect(hint).toBeVisible();
  const tile = page.locator("article", { has: help });
  const [hintBox, helpBox, tileBox] = [
    await hint.boundingBox(),
    await help.boundingBox(),
    await tile.boundingBox(),
  ];
  expect(hintBox && helpBox && tileBox).toBeTruthy();
  const intersects = (a: NonNullable<typeof hintBox>, b: NonNullable<typeof hintBox>) =>
    a.x < b.x + b.width && a.x + a.width > b.x && a.y < b.y + b.height && a.y + a.height > b.y;
  expect(intersects(hintBox!, helpBox!), "il tooltip non copre il «?» che lo apre").toBe(false);
  expect(intersects(hintBox!, tileBox!), "il tooltip non copre la card che descrive").toBe(false);
  await expect(hint).toHaveCSS("pointer-events", "none");
  await shot(page, "10-tooltip-aiuto");

  // tema chiaro
  await page.getByRole("button", { name: "Tema chiaro" }).click();
  await page.mouse.move(0, 0);
  await shot(page, "11-dettaglio-tema-chiaro");

  // elenco progetti con la colonna «prossima verifica»
  await page.getByRole("navigation").getByRole("link", { name: "Progetti" }).click();
  await expect(page.getByRole("row", { name: /SOL-\d{4}-\d{3}/ })).toContainText(
    "Progetto E2E Aderenza",
  );
  await expectAccessible(page, "elenco progetti · tema chiaro");
  await shot(page, "12-elenco-progetti-chiaro");
});
test("Monitoraggio vede ma non modifica", async ({ page }) => {
  await login(page, "demo.monitoraggio");
  await page.getByRole("navigation").getByRole("link", { name: "Progetti" }).click();
  await expect(page.getByRole("link", { name: "Nuovo progetto" })).toHaveCount(0);
  await page.goto("/progetti/nuovo");
  await expect(page).toHaveURL(/\/progetti$/);
});
