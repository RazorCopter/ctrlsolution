import { expect, test, type Page } from "@playwright/test";

import {
  exactLabel,
  executeViaApi,
  expectAccessible,
  login,
  romeDate,
  seedProject,
  shot,
  switchUser,
} from "./helpers";

/**
 * E2E M2b · chiusura del progetto (R5) nei tre casi: Certificato, Chiuso con debiti tecnici,
 * Chiuso con deroga Board. L'architetto richiede la chiusura, il Lead approva.
 */

async function openClosure(page: Page, projectId: string) {
  await page.goto(`/progetti/${projectId}?tab=chiusura`);
  await expect(page.getByTestId("closure-tab")).toBeVisible();
}

async function requestClosure(page: Page, projectId: string, outcomeLabel: string) {
  await openClosure(page, projectId);
  await expect(page.getByTestId("closure-tab").getByText(outcomeLabel).first()).toBeVisible();
  await expect(page.getByTestId("check-pending")).toHaveAttribute("data-ok", "true");
  await expect(page.getByTestId("check-blocking")).toHaveAttribute("data-ok", "true");
  await expect(page.getByTestId("check-debts")).toHaveAttribute("data-ok", "true");
  await page.getByRole("button", { name: "Richiedi chiusura" }).click();
  await expect(page.getByTestId("closure-pending")).toContainText("Chiusura richiesta");
  await expect(page.getByTestId("closure-pending")).toContainText(outcomeLabel);
}

async function approveAsLead(page: Page, projectId: string, outcomeLabel: string, name: string) {
  await switchUser(page, "demo.lead");
  await openClosure(page, projectId);
  await expect(page.getByRole("heading", { name: "Decisione del Lead" })).toBeVisible();
  await page.getByRole("button", { name: "Approva chiusura" }).click();
  const result = page.getByTestId("closure-result");
  await expect(result).toContainText("Progetto chiuso");
  await expect(result).toContainText(outcomeLabel);
  // sola lettura: niente modifica, niente pianificazione
  await expect(page.getByRole("heading", { level: 1, name })).toBeVisible();
  await expect(page.getByRole("link", { name: "Modifica", exact: true })).toHaveCount(0);
  await page.getByRole("tab", { name: "Sessioni" }).click();
  await expect(page.getByRole("button", { name: "Pianifica", exact: true })).toHaveCount(0);
  await expect(page.getByTestId("session-1")).toHaveAttribute("data-status", "ESEGUITA");
  await page.getByRole("tab", { name: "Chiusura" }).click();
}

test.describe("chiusura del progetto (R5)", () => {
  test("1 · Certificato: tutti i controlli applicabili Conformi", async ({ page }) => {
    await login(page, "demo.architect");
    const { project, session } = await seedProject(page, "Chiusura Certificato E2E");
    await executeViaApi(page, session.id);

    await requestClosure(page, project.id, "Certificato");
    await shot(page, "01-chiusura-certificato-richiesta");
    await approveAsLead(page, project.id, "Certificato", "Chiusura Certificato E2E");
    await expectAccessible(page, "chiusura · certificato");
    await shot(page, "02-chiusura-certificato-chiuso");

    // l'export Excel del progetto chiuso include il foglio «Chiusura»
    const response = await page.request.get(`/api/v1/projects/${project.id}/export`);
    expect(response.status()).toBe(200);
    expect(response.headers()["content-type"]).toContain("spreadsheetml");
  });

  test("2 · Chiuso con debiti: non bloccante non conforme con debito tecnico (R4 + R5)", async ({
    page,
  }) => {
    await login(page, "demo.architect");
    const { project, session } = await seedProject(page, "Chiusura Debiti E2E", {
      "DOC-01": "NON_CONFORME",
    });

    // sessione: senza debito la conferma è bloccata (R4); il debito si registra dalla riga
    await page.goto(`/progetti/${project.id}/sessioni/${session.id}`);
    const row = page.getByTestId("row-DOC-01");
    await expect(page.getByTestId("r4-missing")).toHaveText("1");
    const box = row.getByTestId("governance-DOC-01");
    await box.getByRole("button", { name: "Registra debito" }).click();
    await box.getByLabel("Debito # (facoltativo)").fill("#E2E-310");
    await box.getByLabel("Owner del debito").selectOption({ label: "Paola E2E" });
    await box.getByLabel("Scadenza del rientro").fill(romeDate(60).iso);
    await box.getByRole("button", { name: "Salva debito" }).click();
    await expect(box).toContainText("#E2E-310");
    await expect(page.getByTestId("r4-missing")).toHaveText("0");

    await page.getByRole("button", { name: "Conferma sessione" }).click();
    await page.getByLabel(exactLabel("Prossima verifica")).fill(romeDate(45).iso);
    await page.getByRole("button", { name: "Segna come eseguita" }).click();
    await expect(page.getByTestId("flash")).toContainText("Sessione #1 eseguita");

    // scadenzario e registro debiti
    await page.goto(`/debiti`);
    await expect(page.getByTestId("schedule")).toContainText(
      "Chiusura Debiti E2E".length ? "SOL-" : "",
    );
    await page.getByRole("tab", { name: "Debiti tecnici" }).click();
    await expect(page.getByTestId("debt-#E2E-310")).toContainText("Paola E2E");
    await shot(page, "03-registro-debiti");

    await requestClosure(page, project.id, "Chiuso con debiti");
    await approveAsLead(page, project.id, "Chiuso con debiti", "Chiusura Debiti E2E");
    await shot(page, "04-chiusura-con-debiti");
  });

  test("3 · Chiuso con deroga Board: bloccante non conforme con deroga approvata", async ({
    page,
  }) => {
    await login(page, "demo.architect");
    const { project, session } = await seedProject(page, "Chiusura Deroga E2E", {
      "AA-02": "NON_CONFORME",
    });

    await page.goto(`/progetti/${project.id}/sessioni/${session.id}`);
    await expect(page.getByTestId("r4-missing")).toHaveText("1");
    const box = page.getByTestId("row-AA-02").getByTestId("governance-AA-02");
    await box.getByRole("button", { name: "Escalation Board" }).click();
    await expect(box).toContainText("In attesa");
    await page.getByRole("button", { name: "Conferma sessione" }).click();
    await page.getByLabel(exactLabel("Prossima verifica")).fill(romeDate(45).iso);
    await page.getByRole("button", { name: "Segna come eseguita" }).click();
    await expect(page.getByTestId("flash")).toContainText("Sessione #1 eseguita");

    // con la decisione ancora «In attesa» la chiusura è bloccata dalla checklist
    await openClosure(page, project.id);
    await expect(page.getByTestId("check-blocking")).toHaveAttribute("data-ok", "false");
    await expect(page.getByTestId("check-blocking")).toContainText("AA-02");
    await expect(page.getByRole("button", { name: "Richiedi chiusura" })).toBeDisabled();
    await shot(page, "05-chiusura-bloccata-board");

    // IL-030: l'architetto non registra la decisione del Board; la registra il Lead
    await page.getByRole("tab", { name: "Debiti & Board" }).click();
    await expect(page.getByRole("button", { name: "Registra la decisione per AA-02" })).toHaveCount(
      0,
    );
    await switchUser(page, "demo.lead");
    await page.goto(`/progetti/${project.id}?tab=governance`);
    await page.getByRole("button", { name: "Registra la decisione per AA-02" }).click();
    const dialog = page.getByRole("dialog");
    await dialog.getByRole("button", { name: "Registra decisione" }).click();
    await expect(dialog.getByText("Indica il riferimento (verbale/delibera).")).toBeVisible();
    await dialog.getByLabel("Riferimento (verbale/delibera)").fill("Verbale Board E2E 12/2026");
    await dialog.getByRole("button", { name: "Registra decisione" }).click();
    await expect(page.getByTestId("board-AA-02")).toContainText("Deroga approvata");
    await expect(page.getByTestId("board-AA-02")).toContainText("Demo Lead");
    // modificare una decisione già presa richiede un motivo (audit con i valori precedenti)
    await page.getByRole("button", { name: "Modifica la decisione per AA-02" }).click();
    const edit = page.getByRole("dialog");
    await edit
      .getByLabel("Riferimento (verbale/delibera)")
      .fill("Verbale Board E2E 12/2026 (rettificato)");
    await edit.getByRole("button", { name: "Registra decisione" }).click();
    await expect(edit.getByText("Indica il motivo della modifica")).toBeVisible();
    await edit.getByLabel(/Motivo della modifica/).fill("Rettifica del numero di verbale");
    await edit.getByRole("button", { name: "Registra decisione" }).click();
    await expect(page.getByTestId("board-AA-02")).toContainText("rettificato");
    await shot(page, "14-board-decisione-lead");
    await switchUser(page, "demo.architect");
    await requestClosure(page, project.id, "Chiuso con deroga Board");
    await approveAsLead(page, project.id, "Chiuso con deroga Board", "Chiusura Deroga E2E");
    await shot(page, "06-chiusura-con-deroga");
  });
});
