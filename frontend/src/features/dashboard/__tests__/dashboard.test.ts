import { describe, expect, it } from "vitest";

import { filtersFromSearch, filtersToSearch, isFiltered } from "../filters";
import { decimal, formatPp, pct } from "../fmt";

describe("filtri del cruscotto (URL = parametri API)", () => {
  it("senza parametri: periodo 365 giorni, nessun filtro", () => {
    const f = filtersFromSearch(new URLSearchParams());
    expect(f).toMatchObject({ preset: "365", from: "", asOf: "", office: [], scope: [] });
    expect(filtersToSearch(f).toString()).toBe("");
    expect(isFiltered(f)).toBe(false);
  });

  it("round-trip: solo ciò che differisce dal default finisce nell'URL", () => {
    const params = new URLSearchParams(
      "preset=custom&from=2026-05-01&as_of=2026-11-25&office=a,b&scope=DOCUMENTALE&priority=BLOCCANTE",
    );
    const f = filtersFromSearch(params);
    expect(f).toMatchObject({
      preset: "custom",
      from: "2026-05-01",
      asOf: "2026-11-25",
      office: ["a", "b"],
      scope: ["DOCUMENTALE"],
      priority: ["BLOCCANTE"],
    });
    expect(Object.fromEntries(filtersToSearch(f))).toEqual({
      preset: "custom",
      from: "2026-05-01",
      as_of: "2026-11-25",
      office: "a,b",
      scope: "DOCUMENTALE",
      priority: "BLOCCANTE",
    });
    expect(isFiltered(f)).toBe(true);
  });

  it("`from` senza preset implica il periodo personalizzato; un preset ignoto torna al default", () => {
    expect(filtersFromSearch(new URLSearchParams("from=2026-01-01")).preset).toBe("custom");
    expect(filtersFromSearch(new URLSearchParams("preset=boh")).preset).toBe("365");
    // `from` si porta nell'URL solo con il periodo personalizzato
    expect(
      filtersToSearch({
        ...filtersFromSearch(new URLSearchParams()),
        preset: "90",
        from: "2026-01-01",
      }).get("from"),
    ).toBeNull();
  });
});

describe("formati dei KPI", () => {
  it("percentuali già calcolate dal backend, in formato italiano", () => {
    expect(pct("65.91")).toBe("65,91%");
    expect(pct("93.3", 1)).toBe("93,3%");
    expect(pct(null)).toBe("n.d.");
  });

  it("variazione in punti percentuali con segno esplicito", () => {
    expect(formatPp("0.18")).toBe("+0,18 pp");
    expect(formatPp("-2.5")).toBe("−2,50 pp");
    expect(formatPp("0")).toBe("0,00 pp");
    expect(formatPp(null)).toBe("n.d.");
  });
  it("numeri decimali in formato italiano", () => {
    expect(decimal("86.2")).toBe("86,2");
    expect(decimal("68.0")).toBe("68,0");
    expect(decimal(null)).toBe("n.d.");
  });
});
