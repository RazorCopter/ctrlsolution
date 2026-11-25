import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { addDaysIso, daysFromToday, formatDate, relativeDays, todayIso } from "@/lib/dates";
import { countByOutcome, isChanged, liveIaa, type Outcome } from "@/lib/sessions";

describe("IAA live (anteprima, stessa formula del backend)", () => {
  it("Conforme / (esiti - Non applicabili)", () => {
    const outcomes: Outcome[] = [
      ...Array<Outcome>(11).fill("CONFORME"),
      "NON_CONFORME",
      "DA_REVISIONARE",
      "NON_APPLICABILE",
      "DA_REVISIONARE",
    ];
    expect(liveIaa(outcomes)).toBeCloseTo(78.5714, 3); // 11 / 14, come il test di accettazione M0
  });

  it("senza esiti applicabili non c'è indice", () => {
    expect(liveIaa([])).toBeNull();
    expect(liveIaa(["NON_APPLICABILE", "NON_APPLICABILE"])).toBeNull();
  });

  it("conta gli esiti", () => {
    expect(countByOutcome(["CONFORME", "CONFORME", "NON_CONFORME"])).toEqual({
      CONFORME: 2,
      NON_CONFORME: 1,
      DA_REVISIONARE: 0,
      NON_APPLICABILE: 0,
    });
  });
});

describe("R2: marcatura «cambiato»", () => {
  it("serve una base e un valore diverso", () => {
    expect(isChanged(null, "CONFORME")).toBe(false);
    expect(isChanged("CONFORME", "CONFORME")).toBe(false);
    expect(isChanged("NON_CONFORME", "CONFORME")).toBe(true);
  });
});

describe("date di calendario", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date(2026, 10, 25, 23, 30)); // 25/11/2026, sera: niente salti UTC
  });
  afterEach(() => vi.useRealTimers());

  it("oggi e somma di giorni sul calendario locale", () => {
    expect(todayIso()).toBe("2026-11-25");
    expect(addDaysIso("2026-11-25", 30)).toBe("2026-12-25");
    expect(addDaysIso("2026-12-25", 7)).toBe("2027-01-01");
  });

  it("giorni da oggi e formato italiano", () => {
    expect(daysFromToday("2026-12-05")).toBe(10);
    expect(daysFromToday("2026-11-24")).toBe(-1);
    expect(formatDate("2026-11-05")).toBe("05/11/2026");
    expect(formatDate(null)).toBe("–");
    expect(relativeDays("2026-11-26")).toBe("domani");
    expect(relativeDays("2026-12-05")).toBe("tra 10 giorni");
  });
});
