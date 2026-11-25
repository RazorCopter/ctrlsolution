import path from "node:path";

import AxeBuilder from "@axe-core/playwright";
import { expect, type APIResponse, type Page } from "@playwright/test";

export const PASSWORD = "ArchGate-Demo-2026!";
const SHOTS = process.env.E2E_SCREENSHOTS === "1";
const SHOT_DIR = path.resolve("../docs/evidence/m2b"); // cwd = frontend/

/** Data di calendario di Roma (il browser gira in Europe/Rome) + N giorni, in ISO e it-IT. */
export function romeDate(offsetDays: number): { iso: string; it: string } {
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
export function exactLabel(text: string): RegExp {
  return new RegExp(`^${text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\s*\\*?$`);
}

/** Accessibilità (WCAG 2 A/AA): nessuna violazione seria o critica sulla schermata corrente. */
export async function expectAccessible(page: Page, where: string) {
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

export async function shot(page: Page, name: string, dir = SHOT_DIR) {
  if (SHOTS) await page.screenshot({ path: path.join(dir, `${name}.png`), fullPage: false });
}

export async function login(page: Page, username: string) {
  await page.goto("/");
  await page.getByLabel("Nome utente").fill(username);
  await page.getByLabel(exactLabel("Password")).fill(PASSWORD);
  await page.getByRole("button", { name: "Accedi" }).click();
  await expect(page.getByRole("button", { name: "Menu account" })).toBeVisible();
}

export async function logout(page: Page) {
  await page.getByRole("button", { name: "Menu account" }).click();
  await page.getByRole("menuitem", { name: "Esci" }).click();
  await expect(page.getByRole("button", { name: "Accedi" })).toBeVisible();
}

export async function switchUser(page: Page, username: string) {
  await logout(page);
  await login(page, username);
}

export async function pickOption(page: Page, combobox: string, query: string, option: string) {
  const input = page.getByRole("combobox", { name: combobox, exact: true });
  await input.click();
  await input.fill(query);
  await page.getByRole("option", { name: option }).click();
}

// ── Preparazione dati via API (stessa sessione del browser) ────────────────

async function csrf(page: Page): Promise<string> {
  const cookies = await page.context().cookies();
  return cookies.find((c) => c.name === "ag_csrftoken")?.value ?? "";
}

export async function apiGet<T>(page: Page, url: string): Promise<T> {
  const response = await page.request.get(`/api/v1${url}`);
  expect(response.ok(), `GET ${url}: ${await response.text()}`).toBeTruthy();
  return (await response.json()) as T;
}

export async function apiSend<T>(
  page: Page,
  method: "post" | "patch",
  url: string,
  data: unknown,
): Promise<T> {
  const response: APIResponse = await page.request[method](`/api/v1${url}`, {
    data,
    headers: { "X-CSRFToken": await csrf(page) },
  });
  expect(
    response.status(),
    `${method.toUpperCase()} ${url}: ${await response.text()}`,
  ).toBeLessThan(300);
  return (await response.json()) as T;
}

interface Assessment {
  id: string;
  code: string;
  outcome: string;
  version: number;
}
interface Project {
  id: string;
  code: string;
  version: number;
}
interface Session {
  id: string;
  assessments: Assessment[];
}

/**
 * Censisce un progetto (come utente corrente) e compila la prima sessione: tutti i controlli
 * applicabili Conformi, tranne `overrides` {codice: esito}. Restituisce progetto e sessione.
 */
export async function seedProject(
  page: Page,
  name: string,
  overrides: Record<string, string> = {},
  officeId?: string,
): Promise<{ project: Project; session: Session }> {
  const offices = await apiGet<{ id: string }[]>(page, "/registry/offices?active=true");
  const persons = await apiGet<{ id: string; kind: string }[]>(
    page,
    "/registry/persons?active=true",
  );
  const pm = persons.find((p) => p.kind === "PM");
  const project = await apiSend<Project>(page, "post", "/projects", {
    name,
    change_office: officeId ?? offices[0]?.id,
    pm: pm?.id,
    first_verification_date: romeDate(14).iso,
  });
  const sessions = await apiGet<{ id: string }[]>(page, `/projects/${project.id}/sessions`);
  const session = await apiGet<Session>(page, `/sessions/${sessions[0]?.id}`);
  const items = session.assessments
    .filter((a) => a.outcome !== "NON_APPLICABILE")
    .map((a) => ({
      id: a.id,
      outcome: overrides[a.code] ?? "CONFORME",
      note: overrides[a.code] ? "Non conforme (E2E)" : "ok",
    }));
  const saved = await apiSend<Session>(page, "post", `/sessions/${session.id}/save`, { items });
  return { project, session: saved };
}

export async function executeViaApi(page: Page, sessionId: string, nextInDays = 45) {
  return apiSend(page, "post", `/sessions/${sessionId}/execute`, {
    executed_date: romeDate(0).iso,
    next_verification_date: romeDate(nextInDays).iso,
  });
}
