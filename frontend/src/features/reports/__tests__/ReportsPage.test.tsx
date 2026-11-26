import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ReportsPage } from "../ReportsPage";
import { failedReport, listOf, makeReport, mockApi, renderWithProviders } from "./helpers";

vi.mock("@/features/auth/session", () => ({
  useSession: () => ({
    session: { id: 5, username: "demo.lead", capabilities: ["reports.generate"] },
  }),
}));

afterEach(() => vi.unstubAllGlobals());

const ready = makeReport();
const failed = failedReport({
  id: "22222222-2222-2222-2222-222222222222",
  kind: "project",
  title: "Scheda SOL-2026-002 BCBS239 Profittability al 24/11/2026",
  project: { id: "p-2", code: "SOL-2026-002", name: "BCBS239 Profittability" },
  historical: false,
  files_count: 2,
});
const mixed = failedReport({
  id: "33333333-3333-3333-3333-333333333333",
  title: "Report con PDF precedente",
  can_download: true,
  files_count: 2,
});

function rows() {
  return screen.getAllByTestId("report-row");
}

describe("pagina Report", () => {
  it("elenca i report con tipo, stato (testo + simbolo), riferimento, autore, pagine e dimensione", async () => {
    mockApi({ "GET /reports": () => ({ body: listOf(ready, failed) }) });
    renderWithProviders(<ReportsPage />);
    await screen.findAllByTestId("report-row");
    const [first, second] = rows() as [HTMLElement, HTMLElement];
    expect(first).toHaveTextContent("Report di portafoglio al 25/11/2026");
    expect(first).toHaveTextContent("Portafoglio");
    expect(within(first).getByTestId("report-status")).toHaveTextContent("✓Pronto");
    expect(first).toHaveTextContent("25/11/2026");
    expect(first).toHaveTextContent("◆ storico");
    expect(first).toHaveTextContent("Lea Lead");
    expect(first).toHaveTextContent("28 pagine");
    expect(first).toHaveTextContent("272,5 KB");
    expect(within(second).getByTestId("report-status")).toHaveTextContent("✕Errore");
    expect(second).toHaveTextContent("Scheda progetto");
    expect(within(second).getByRole("link", { name: "SOL-2026-002" })).toHaveAttribute(
      "href",
      "/progetti/p-2",
    );
    expect(second).toHaveTextContent("2 rendering");
  });

  it("azioni: Scarica solo se esiste un PDF, retry con etichetta diversa per READY e FAILED", async () => {
    mockApi({ "GET /reports": () => ({ body: listOf(ready, failed, mixed) }) });
    renderWithProviders(<ReportsPage />);
    await screen.findAllByTestId("report-row");
    const [a, b, c] = rows() as [HTMLElement, HTMLElement, HTMLElement];
    expect(within(a).getByRole("link", { name: /scarica/i })).toHaveAttribute(
      "href",
      "/api/v1/reports/11111111-1111-1111-1111-111111111111/download",
    );
    expect(within(a).getByRole("button", { name: /renderizza di nuovo/i })).toBeInTheDocument();
    expect(within(a).getByRole("button", { name: /dettagli di/i })).toBeInTheDocument();
    expect(within(b).queryByRole("link", { name: /scarica/i })).not.toBeInTheDocument();
    expect(within(b).getByRole("button", { name: /riprova rendering/i })).toBeInTheDocument();
    expect(within(c).getByRole("link", { name: /scarica/i })).toBeInTheDocument(); // ultimo FAILED ma PDF precedente valido
    expect(within(c).getByRole("button", { name: /riprova rendering/i })).toBeInTheDocument();
  });

  it("«Riprova rendering» usa l'endpoint di rendering e comunica l'esito senza ricaricare la pagina", async () => {
    const user = userEvent.setup();
    const calls = mockApi({
      "GET /reports": () => ({ body: listOf(failed) }),
      "POST /reports/22222222-2222-2222-2222-222222222222/render": () => ({
        status: 201,
        body: makeReport({ id: failed.id }),
      }),
    });
    renderWithProviders(<ReportsPage />);
    await screen.findAllByTestId("report-row");
    await user.click(screen.getByRole("button", { name: /riprova rendering/i }));
    expect(await screen.findByText("✓ Nuovo PDF generato.")).toBeInTheDocument();
    expect(calls.filter((c) => c.method === "POST").map((c) => c.url)).toEqual([
      "/reports/22222222-2222-2222-2222-222222222222/render",
    ]);
  });

  it("un rendering che fallisce ancora lo dice e conserva la possibilità di riprovare", async () => {
    const user = userEvent.setup();
    mockApi({
      "GET /reports": () => ({ body: listOf(ready) }),
      "POST /reports/11111111-1111-1111-1111-111111111111/render": () => ({
        status: 201,
        body: failedReport({ id: ready.id }),
      }),
    });
    renderWithProviders(<ReportsPage />);
    await screen.findAllByTestId("report-row");
    await user.click(screen.getByRole("button", { name: /renderizza di nuovo/i }));
    expect(
      await screen.findByText(/rendering non riuscito: lo snapshot è conservato/i),
    ).toBeInTheDocument();
  });

  it("un errore API sul retry è mostrato in italiano", async () => {
    const user = userEvent.setup();
    mockApi({
      "GET /reports": () => ({ body: listOf(ready) }),
      "POST /reports/11111111-1111-1111-1111-111111111111/render": () => ({
        status: 409,
        body: {
          type: "x",
          title: "Conflitto",
          status: 409,
          code: "report-integrita",
          detail: "Lo snapshot non supera il controllo di integrità.",
        },
      }),
    });
    renderWithProviders(<ReportsPage />);
    await screen.findAllByTestId("report-row");
    await user.click(screen.getByRole("button", { name: /renderizza di nuovo/i }));
    expect(await screen.findByText(/non supera il controllo di integrità/i)).toBeInTheDocument();
  });

  it("i filtri diventano parametri dell'API (tipo, stato, date, solo i miei)", async () => {
    const user = userEvent.setup();
    const calls = mockApi({ "GET /reports": () => ({ body: listOf(ready) }) });
    renderWithProviders(<ReportsPage />);
    await screen.findAllByTestId("report-row");
    await user.selectOptions(screen.getByLabelText("Tipo"), "project");
    await user.selectOptions(screen.getByLabelText("Stato"), "FAILED");
    await user.click(screen.getByRole("checkbox", { name: /solo i miei/i }));
    await waitFor(() =>
      expect(calls.at(-1)?.url).toBe("/reports?kind=project&status=FAILED&generated_by=5"),
    );
    await user.click(screen.getByRole("button", { name: /azzera filtri/i }));
    await waitFor(() => expect(calls.at(-1)?.url).toBe("/reports?"));
  });

  it("stato vuoto, errore e «Carica altri»", async () => {
    const user = userEvent.setup();
    mockApi({ "GET /reports": () => ({ body: listOf() }) });
    const { unmount } = renderWithProviders(<ReportsPage />);
    expect(await screen.findByText("Nessun report generato")).toBeInTheDocument();
    unmount();

    mockApi({
      "GET /reports": () => ({
        status: 500,
        body: { type: "x", title: "Errore", status: 500, code: "http-500" },
      }),
    });
    const second = renderWithProviders(<ReportsPage />);
    expect(await screen.findByText("Impossibile caricare i report")).toBeInTheDocument();
    second.unmount();

    const calls = mockApi({
      "GET /reports": (call) =>
        call.url.includes("cursor=abc")
          ? { body: listOf(failed) }
          : { body: { results: [ready], next: "http://x/api/v1/reports?cursor=abc" } },
    });
    renderWithProviders(<ReportsPage />);
    await screen.findAllByTestId("report-row");
    await user.click(screen.getByRole("button", { name: /carica altri report/i }));
    await waitFor(() => expect(rows()).toHaveLength(2));
    expect(calls.at(-1)?.url).toContain("cursor=abc");
    expect(screen.queryByRole("button", { name: /carica altri report/i })).not.toBeInTheDocument();
  });

  it("i dettagli mostrano identificativi e impronte, mai il payload", async () => {
    const user = userEvent.setup();
    mockApi({
      "GET /reports": () => ({ body: listOf(ready) }),
      "GET /reports/11111111-1111-1111-1111-111111111111": () => ({
        body: makeReport({ payload_intact: true, ready_file_intact: false }),
      }),
    });
    renderWithProviders(<ReportsPage />);
    await screen.findAllByTestId("report-row");
    await user.click(screen.getByRole("button", { name: /dettagli di/i }));
    const details = await screen.findByTestId("report-details");
    expect(details).toHaveTextContent("11111111-1111-1111-1111-111111111111");
    expect(details).toHaveTextContent("a".repeat(64));
    expect(details).toHaveTextContent("f".repeat(64));
    expect(details).toHaveTextContent("Appendice A (schede progetto) inclusa");
    expect(details).toHaveTextContent("Stati: ATTIVO");
    expect(details).toHaveTextContent("1 / reports-1.0");
    expect(screen.getByTestId("payload-intact")).toHaveTextContent("✓ Snapshot integro");
    expect(screen.getByTestId("file-intact")).toHaveTextContent("✕ File mancante o alterato");
    expect(within(screen.getByTestId("report-files")).getAllByRole("row")).toHaveLength(2);
    expect(details.textContent).not.toContain("dashboard");
  });
});
