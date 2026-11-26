import { describe, expect, it } from "vitest";

import { filtersFromSearch } from "@/features/dashboard/filters";

import {
  buildPortfolioRequest,
  buildProjectRequest,
  describeFilters,
  failureMessage,
  formatBytes,
  formatPages,
  isHistorical,
} from "../lib";
import { reportListQuery } from "../queries";

describe("formattazione di dimensione e pagine", () => {
  it("dimensione leggibile con separatori italiani", () => {
    expect(formatBytes(512)).toBe("512 B");
    expect(formatBytes(48_230)).toBe("47,1 KB");
    expect(formatBytes(2_400_000)).toBe("2,3 MB");
    expect(formatBytes(null)).toBe("—");
  });
  it("pagine al singolare e al plurale", () => {
    expect(formatPages(1)).toBe("1 pagina");
    expect(formatPages(28)).toBe("28 pagine");
    expect(formatPages(undefined)).toBe("—");
  });
});

describe("richiesta del report di portafoglio = filtri correnti della dashboard", () => {
  it("senza filtri: periodo predefinito e Appendice A inclusa", () => {
    const body = buildPortfolioRequest(filtersFromSearch(new URLSearchParams()), true);
    expect(body).toEqual({ kind: "portfolio", preset: "365", include_project_appendix: true });
  });

  it("invia data, periodo personalizzato e tutte le liste di filtro come nell'URL", () => {
    const filters = filtersFromSearch(
      new URLSearchParams(
        "preset=custom&from=2026-05-01&as_of=2026-11-25&office=a,b&architect=7&status=ATTIVO&scope=DOCUMENTALE&priority=BLOCCANTE",
      ),
    );
    expect(buildPortfolioRequest(filters, false)).toEqual({
      kind: "portfolio",
      preset: "custom",
      from: "2026-05-01",
      as_of: "2026-11-25",
      office: ["a", "b"],
      architect: ["7"],
      status: ["ATTIVO"],
      scope: ["DOCUMENTALE"],
      priority: ["BLOCCANTE"],
      include_project_appendix: false,
    });
  });

  it("un preset non personalizzato non invia `from`", () => {
    const filters = { ...filtersFromSearch(new URLSearchParams("preset=90")), from: "2026-01-01" };
    expect(buildPortfolioRequest(filters, true)).not.toHaveProperty("from");
  });

  it("la scheda progetto porta solo progetto e data", () => {
    expect(buildProjectRequest("p-1")).toEqual({ kind: "project", project_id: "p-1" });
    expect(buildProjectRequest("p-1", "2026-11-25")).toEqual({
      kind: "project",
      project_id: "p-1",
      as_of: "2026-11-25",
    });
  });
});

describe("riepilogo dei filtri attivi", () => {
  it("usa i nomi delle opzioni quando noti, altrimenti l'id", () => {
    const filters = filtersFromSearch(new URLSearchParams("office=u1,u9&status=ATTIVO"));
    expect(
      describeFilters(filters, {
        offices: [{ id: "u1", name: "Data & BI" }],
        statuses: [{ id: "ATTIVO", name: "Attivo" }],
      }),
    ).toEqual([
      { label: "Ufficio", value: "Data & BI, u9" },
      { label: "Stato", value: "Attivo" },
    ]);
    expect(describeFilters(filtersFromSearch(new URLSearchParams()), undefined)).toEqual([]);
  });
});

describe("avvertenza storica (IL-045)", () => {
  it("storico solo se la data di riferimento precede oggi", () => {
    expect(isHistorical("2026-11-25", "2026-11-26")).toBe(true);
    expect(isHistorical("2026-11-26", "2026-11-26")).toBe(false);
    expect(isHistorical(undefined, "2026-11-26")).toBe(false);
  });
});

describe("messaggi e query dell'elenco", () => {
  it("il fallimento dice che lo snapshot è conservato", () => {
    expect(failureMessage("RuntimeError: x")).toContain("snapshot dei dati è stato conservato");
    expect(failureMessage(null)).toContain("riprovando il rendering");
  });
  it("filtri dell'elenco verso i parametri dell'API", () => {
    const f = {
      kind: "project",
      status: "FAILED",
      generatedFrom: "2026-11-01",
      generatedTo: "",
      mine: true,
    };
    expect(reportListQuery(f, 5)).toBe(
      "kind=project&status=FAILED&generated_from=2026-11-01&generated_by=5",
    );
    expect(reportListQuery({ ...f, kind: "", status: "", generatedFrom: "", mine: false }, 5)).toBe(
      "",
    );
  });
});
