import type { ReactElement } from "react";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";

import type { Report, ReportDetail } from "../types";

export function renderWithProviders(ui: ReactElement, route = "/") {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[route]}>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}

export function makeReport(overrides: Partial<ReportDetail> = {}): ReportDetail {
  const file = {
    id: "f1",
    status: "READY" as const,
    pages: 28,
    bytes: 279_000,
    sha256: "f".repeat(64),
    renderer: "reportlab",
    renderer_version: "ctrl-pdf-1.0",
    error: null,
    created_at: "2026-11-26T09:30:00+00:00",
    created_by: "demo.lead",
  };
  return {
    id: "11111111-1111-1111-1111-111111111111",
    kind: "portfolio",
    title: "Report di portafoglio al 25/11/2026",
    project: null,
    as_of: "2026-11-25",
    date_from: "2026-01-01",
    preset: "custom",
    generated_at: "2026-11-26T09:30:00+00:00",
    generated_by: { id: 1, username: "demo.lead", name: "Lea Lead" },
    historical: true,
    options: { include_project_appendix: true },
    schema_version: "1",
    generator_version: "reports-1.0",
    payload_sha256: "a".repeat(64),
    status: "READY",
    latest_file: file,
    ready_file: file,
    files_count: 1,
    can_download: true,
    pages: 28,
    bytes: 279_000,
    renderer: "reportlab",
    renderer_version: "ctrl-pdf-1.0",
    file_sha256: "f".repeat(64),
    filters: { preset: "custom", statuses: ["ATTIVO"], offices: [] },
    kpi_params: {
      weight_blocking: 2,
      weight_non_blocking: 1,
      readiness_days: 30,
      coverage_days: 45,
    },
    catalog_versions: [{ code: "2026.1", status: "PUBLISHED" }],
    files: [file],
    payload_intact: true,
    ready_file_intact: true,
    ...overrides,
  };
}

export const failedReport = (overrides: Partial<ReportDetail> = {}): ReportDetail =>
  makeReport({
    status: "FAILED",
    ready_file: null,
    can_download: false,
    pages: null,
    bytes: null,
    file_sha256: null,
    latest_file: {
      id: "f2",
      status: "FAILED",
      pages: null,
      bytes: null,
      sha256: null,
      renderer: "reportlab",
      renderer_version: "ctrl-pdf-1.0",
      error: "RuntimeError: font mancante",
      created_at: "2026-11-26T09:30:00+00:00",
      created_by: "demo.lead",
    },
    ...overrides,
  });

export type Call = { url: string; method: string; body: Record<string, unknown> | null };

/** `fetch` finto: risponde per "METODO /percorso" e registra le chiamate. */
export function mockApi(
  routes: Record<
    string,
    (call: Call) => { status?: number; body: unknown } | Promise<{ status?: number; body: unknown }>
  >,
) {
  const calls: Call[] = [];
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const raw = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    const url = raw.replace(/^\/api\/v1/, "");
    const method = (init?.method ?? "GET").toUpperCase();
    const call: Call = {
      url,
      method,
      body:
        typeof init?.body === "string" ? (JSON.parse(init.body) as Record<string, unknown>) : null,
    };
    calls.push(call);
    const key = Object.keys(routes).find((k) => {
      const [m, ...rest] = k.split(" ");
      const path = rest.join(" ");
      return m === method && (url === path || url.startsWith(`${path}?`));
    });
    if (!key) throw new Error(`Chiamata non prevista: ${method} ${url}`);
    const { status = 200, body } = await routes[key]!(call);
    return new Response(JSON.stringify(body), {
      status,
      headers: { "Content-Type": status >= 400 ? "application/problem+json" : "application/json" },
    });
  });
  vi.stubGlobal("fetch", fetchMock);
  return calls;
}

export function listOf(...results: Report[]) {
  return { results, next: null };
}
