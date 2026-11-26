import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { filtersFromSearch } from "@/features/dashboard/filters";
import type { Dashboard } from "@/features/dashboard/types";
import { todayIso } from "@/lib/dates";

import { ProjectReportButton, PortfolioReportButton } from "../ReportButtons";
import { failedReport, makeReport, mockApi, renderWithProviders } from "./helpers";

const dashboard = {
  as_of: "2026-11-25",
  from: "2026-01-01",
  options: {
    offices: [{ id: "u1", name: "Data & BI" }],
    architects: [],
    statuses: [{ id: "ATTIVO", name: "Attivo" }],
    scopes: [],
    priorities: [],
  },
} as unknown as Dashboard;

const filters = filtersFromSearch(
  new URLSearchParams("preset=custom&from=2026-01-01&as_of=2026-11-25&office=u1&status=ATTIVO"),
);

afterEach(() => vi.unstubAllGlobals());

async function openPortfolio(user: ReturnType<typeof userEvent.setup>) {
  renderWithProviders(<PortfolioReportButton filters={filters} data={dashboard} />);
  await user.click(screen.getByRole("button", { name: /genera report pdf/i }));
  return screen.findByRole("dialog");
}

describe("dialog del report di portafoglio", () => {
  it("mostra data, periodo e filtri attivi e include l'Appendice A per default", async () => {
    const user = userEvent.setup();
    const dialog = await openPortfolio(user);
    expect(dialog).toHaveAccessibleName("Report di portafoglio");
    const summary = screen.getByTestId("report-summary");
    expect(summary).toHaveTextContent("Report Portafoglio");
    expect(summary).toHaveTextContent("25/11/2026");
    expect(summary).toHaveTextContent("dal 01/01/2026 al 25/11/2026");
    expect(summary).toHaveTextContent("Ufficio: Data & BI");
    expect(summary).toHaveTextContent("Stato: Attivo");
    const checkbox = screen.getByRole("checkbox", {
      name: /includi schede progetto in appendice a/i,
    });
    expect(checkbox).toBeChecked();
    expect(
      screen.getByText(/aggiunge una scheda per ogni progetto nel perimetro/i),
    ).toBeInTheDocument();
  });

  it("avverte quando la data di riferimento è storica (IL-045)", async () => {
    const user = userEvent.setup();
    await openPortfolio(user);
    expect(screen.getByTestId("historical-notice")).toHaveTextContent(/report storico/i);
    expect(screen.getByTestId("historical-notice")).toHaveTextContent(/prossima verifica/i);
  });

  it("non mostra l'avvertenza storica per un report di oggi", async () => {
    const user = userEvent.setup();
    const today = { ...dashboard, as_of: todayIso() } as Dashboard;
    renderWithProviders(<PortfolioReportButton filters={{ ...filters, asOf: "" }} data={today} />);
    await user.click(screen.getByRole("button", { name: /genera report pdf/i }));
    await screen.findByRole("dialog");
    expect(screen.queryByTestId("historical-notice")).not.toBeInTheDocument();
  });

  it("invia alla API esattamente i filtri correnti e l'opzione dell'appendice", async () => {
    const user = userEvent.setup();
    const calls = mockApi({ "POST /reports": () => ({ status: 201, body: makeReport() }) });
    await openPortfolio(user);
    await user.click(screen.getByRole("button", { name: "Genera PDF" }));
    await screen.findByTestId("report-ready");
    expect(calls).toHaveLength(1);
    expect(calls[0]).toMatchObject({
      method: "POST",
      url: "/reports",
      body: {
        kind: "portfolio",
        preset: "custom",
        from: "2026-01-01",
        as_of: "2026-11-25",
        office: ["u1"],
        status: ["ATTIVO"],
        include_project_appendix: true,
      },
    });
  });

  it("senza appendice invia include_project_appendix=false", async () => {
    const user = userEvent.setup();
    const calls = mockApi({ "POST /reports": () => ({ status: 201, body: makeReport() }) });
    await openPortfolio(user);
    await user.click(screen.getByRole("checkbox", { name: /includi schede progetto/i }));
    await user.click(screen.getByRole("button", { name: "Genera PDF" }));
    await screen.findByTestId("report-ready");
    expect(calls[0]?.body).toMatchObject({ include_project_appendix: false });
  });

  it("durante la generazione mostra lo stato e impedisce il doppio invio", async () => {
    const user = userEvent.setup();
    let release: (value: unknown) => void = () => undefined;
    const gate = new Promise((resolve) => (release = resolve));
    const calls = mockApi({
      "POST /reports": async () => {
        await gate;
        return { status: 201, body: makeReport() };
      },
    });
    await openPortfolio(user);
    const button = screen.getByRole("button", { name: "Genera PDF" });
    await user.click(button);
    const busy = await screen.findByRole("button", { name: /generazione pdf/i });
    expect(busy).toBeDisabled();
    expect(screen.getByRole("dialog")).toHaveAttribute("aria-busy", "true");
    await user.click(busy);
    await user.keyboard("{Escape}");
    expect(screen.getByRole("dialog")).toBeInTheDocument(); // non si chiude mentre genera
    release(null);
    await screen.findByTestId("report-ready");
    expect(calls).toHaveLength(1);
  });

  it("a PDF pronto offre scarica (link normale) e vai ai report", async () => {
    const user = userEvent.setup();
    mockApi({ "POST /reports": () => ({ status: 201, body: makeReport() }) });
    await openPortfolio(user);
    await user.click(screen.getByRole("button", { name: "Genera PDF" }));
    const ready = await screen.findByTestId("report-ready");
    expect(ready).toHaveTextContent("28 pagine");
    expect(ready).toHaveTextContent("272,5 KB");
    const download = screen.getByRole("link", { name: /scarica pdf/i });
    expect(download).toHaveAttribute(
      "href",
      "/api/v1/reports/11111111-1111-1111-1111-111111111111/download",
    );
    expect(download).toHaveAttribute("download");
    expect(screen.getByRole("link", { name: /vai ai report/i })).toHaveAttribute("href", "/report");
  });

  it("se il PDF fallisce spiega che lo snapshot è conservato e permette il retry senza ricrearlo", async () => {
    const user = userEvent.setup();
    const calls = mockApi({
      "POST /reports": () => ({ status: 201, body: failedReport() }),
      "POST /reports/11111111-1111-1111-1111-111111111111/render": () => ({
        status: 201,
        body: makeReport({ files_count: 2 }),
      }),
    });
    await openPortfolio(user);
    await user.click(screen.getByRole("button", { name: "Genera PDF" }));
    const alert = await screen.findByTestId("report-failed");
    expect(alert).toHaveTextContent("snapshot dei dati è stato conservato");
    expect(alert).toHaveTextContent("font mancante");
    expect(screen.queryByRole("link", { name: /scarica pdf/i })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /riprova rendering/i }));
    await screen.findByTestId("report-ready");
    expect(calls.map((c) => `${c.method} ${c.url}`)).toEqual([
      "POST /reports",
      "POST /reports/11111111-1111-1111-1111-111111111111/render",
    ]); // il retry usa l'endpoint di rendering: nessun nuovo snapshot
    expect(calls[1]?.body).toBeNull();
  });

  it("un errore della API (es. data futura) è mostrato in italiano e si può correggere", async () => {
    const user = userEvent.setup();
    mockApi({
      "POST /reports": () => ({
        status: 400,
        body: {
          type: "x",
          title: "Richiesta non valida",
          status: 400,
          code: "regola-r1",
          detail:
            "La data di riferimento non può essere futura: le sessioni future non contano (R1).",
          errors: [
            {
              campo: "as_of",
              messaggio:
                "La data di riferimento non può essere futura: le sessioni future non contano (R1).",
            },
          ],
        },
      }),
    });
    await openPortfolio(user);
    await user.click(screen.getByRole("button", { name: "Genera PDF" }));
    expect(await screen.findByTestId("report-error")).toHaveTextContent(/non può essere futura/i);
    expect(screen.getByRole("button", { name: "Genera PDF" })).toBeEnabled(); // riprovabile
    expect(screen.queryByTestId("report-ready")).not.toBeInTheDocument();
  });

  it("un errore di rete non espone dettagli tecnici", async () => {
    const user = userEvent.setup();
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    await openPortfolio(user);
    await user.click(screen.getByRole("button", { name: "Genera PDF" }));
    expect(await screen.findByTestId("report-error")).toHaveTextContent(
      /impossibile contattare il server/i,
    );
  });

  it("il pulsante è disattivato finché i dati della dashboard non sono pronti", () => {
    renderWithProviders(<PortfolioReportButton filters={filters} data={undefined} />);
    expect(screen.getByRole("button", { name: /genera report pdf/i })).toBeDisabled();
  });
});

describe("dialog della scheda progetto", () => {
  const project = {
    id: "p-1",
    code: "SOL-2026-002",
    name: "BCBS239 Profittability",
    last_session: { seq: 3, date: "2026-11-24" },
  };

  it("riassume progetto, data e ultima verifica e invia kind=project", async () => {
    const user = userEvent.setup();
    const calls = mockApi({
      "POST /reports": () => ({
        status: 201,
        body: makeReport({ kind: "project", title: "Scheda SOL-2026-002" }),
      }),
    });
    renderWithProviders(<ProjectReportButton project={project} />);
    await user.click(screen.getByRole("button", { name: /genera scheda pdf/i }));
    const summary = await screen.findByTestId("report-summary");
    expect(summary).toHaveTextContent("SOL-2026-002 BCBS239 Profittability");
    expect(summary).toHaveTextContent("Sessione #3 del 24/11/2026");
    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument(); // nessuna opzione inutile
    expect(screen.queryByTestId("historical-notice")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Genera PDF" }));
    await waitFor(() => expect(screen.getByTestId("report-ready")).toBeInTheDocument());
    expect(calls[0]?.body).toEqual({ kind: "project", project_id: "p-1" });
    expect(screen.getByRole("link", { name: /scarica pdf/i })).toBeInTheDocument();
  });

  it("senza sessioni eseguite lo dichiara; con data storica mostra l'avvertenza", async () => {
    const user = userEvent.setup();
    renderWithProviders(
      <ProjectReportButton project={{ ...project, last_session: null }} asOf="2026-01-10" />,
    );
    await user.click(screen.getByRole("button", { name: /genera scheda pdf/i }));
    expect(await screen.findByTestId("report-summary")).toHaveTextContent(
      "Nessuna sessione eseguita",
    );
    expect(screen.getByTestId("historical-notice")).toBeInTheDocument();
  });
});
