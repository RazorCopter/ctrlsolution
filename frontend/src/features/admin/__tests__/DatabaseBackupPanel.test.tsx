import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { mockApi, renderWithProviders } from "@/features/reports/__tests__/helpers";

import { DatabaseBackupPanel } from "../DatabaseBackupPanel";

afterEach(() => vi.unstubAllGlobals());

const BASE_STATUS = {
  database: {
    ok: true,
    detail: "ok",
    engine: "PostgreSQL",
    version: "PostgreSQL 17.2 on x86_64",
    database_name: "ctrl_solution",
    size_bytes: 16_000_000,
    migrations_pending: [],
    migrations_up_to_date: true,
  },
  media_root: {
    exists: true,
    writable: true,
    total_bytes: 500_000_000_000,
    used_bytes: 300_000_000_000,
    free_bytes: 200_000_000_000,
    free_pct: 40,
  },
  last_backup: {
    backup_id: "20261126-100000",
    created_at: "2026-11-26T10:00:00+01:00",
    status: "READY" as const,
    db_bytes: 150_000,
    media_bytes: 900_000,
    db_sha256: "a".repeat(64),
    media_sha256: "b".repeat(64),
    db_present: true,
    media_present: true,
    encrypted: false,
  },
  backups_count: 1,
  reports: { snapshots_total: 6, files_total: 6, files_failed: 0 },
  last_import_batch: {
    id: "batch-1",
    source_filename: "ControlliSolution_2026.xlsx",
    status: "APPLIED",
    applied_at: "2026-11-25T08:00:00+01:00",
    can_rollback: true,
    rollback_blockers: [],
  },
  environment: { debug: true, allow_test_reset: false },
};

describe("pagina Database & Backup", () => {
  it("mostra stato database, MEDIA_ROOT, ultimo backup, report e ultimo import", async () => {
    mockApi({
      "GET /system/status": () => ({ body: BASE_STATUS }),
      "GET /system/backups": () => ({ body: { results: [BASE_STATUS.last_backup] } }),
    });
    renderWithProviders(<DatabaseBackupPanel />);

    expect(await screen.findByText("ctrl_solution")).toBeInTheDocument();
    expect(screen.getByText("Tutte applicate")).toBeInTheDocument();
    expect(screen.getAllByText("20261126-100000").length).toBeGreaterThan(0);
    expect(screen.getByText("ControlliSolution_2026.xlsx")).toBeInTheDocument();
    expect(screen.getByText("Disponibile")).toBeInTheDocument();
  });

  it("crea un backup e mostra l'esito READY con gli hash", async () => {
    const user = userEvent.setup();
    mockApi({
      "GET /system/status": () => ({ body: BASE_STATUS }),
      "GET /system/backups": () => ({ body: { results: [] } }),
      "POST /system/backups": () => ({
        status: 201,
        body: { ...BASE_STATUS.last_backup, backup_id: "20261126-110000" },
      }),
    });
    renderWithProviders(<DatabaseBackupPanel />);
    await screen.findByText("ctrl_solution");

    await user.click(screen.getByRole("button", { name: /crea backup/i }));
    const banner = await screen.findByRole("status");
    expect(banner).toHaveTextContent("READY");
    expect(banner).toHaveTextContent("20261126-110000");
  });

  it("mostra l'errore se il backup fallisce (es. BACKUP_DIR non configurato)", async () => {
    const user = userEvent.setup();
    mockApi({
      "GET /system/status": () => ({ body: BASE_STATUS }),
      "GET /system/backups": () => ({ body: { results: [] } }),
      "POST /system/backups": () => ({
        status: 502,
        body: {
          type: "about:blank",
          title: "Errore",
          status: 502,
          code: "http-502",
          detail: "Backup non riuscito.",
        },
      }),
    });
    renderWithProviders(<DatabaseBackupPanel />);
    await screen.findByText("ctrl_solution");

    await user.click(screen.getByRole("button", { name: /crea backup/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/non riuscito/i);
  });

  it("verifica l'integrità di un backup e mostra INTEGRO senza eseguire un ripristino", async () => {
    const user = userEvent.setup();
    const calls = mockApi({
      "GET /system/status": () => ({ body: BASE_STATUS }),
      "GET /system/backups": () => ({ body: { results: [BASE_STATUS.last_backup] } }),
      "POST /system/backups/20261126-100000/verify": () => ({
        body: { backup_id: "20261126-100000", integrity: "INTEGRO", missing: [] },
      }),
    });
    renderWithProviders(<DatabaseBackupPanel />);
    await screen.findAllByText("20261126-100000");

    await user.click(screen.getAllByRole("button", { name: /verifica integrità/i })[0]!);
    expect(await screen.findByText(/INTEGRO/)).toBeInTheDocument();
    expect(calls.some((c) => c.method === "POST" && c.url.includes("/verify"))).toBe(true);
    expect(calls.some((c) => c.url.toLowerCase().includes("restore") && c.method !== "GET")).toBe(
      false,
    );
  });

  it("prepara il piano di ripristino senza eseguirlo (solo informazioni e comando operatore)", async () => {
    const user = userEvent.setup();
    mockApi({
      "GET /system/status": () => ({ body: BASE_STATUS }),
      "GET /system/backups": () => ({ body: { results: [BASE_STATUS.last_backup] } }),
      "GET /system/backups/20261126-100000/restore-plan": () => ({
        body: {
          backup_id: "20261126-100000",
          operator_command:
            "deploy/scripts/restore.sh --backup 20261126-100000 --confirm-restore 20261126-100000",
          notice:
            "Il ripristino richiede l'arresto controllato dell'applicazione ed è eseguito dall'operatore.",
        },
      }),
    });
    renderWithProviders(<DatabaseBackupPanel />);
    await screen.findAllByText("20261126-100000");

    await user.click(screen.getAllByRole("button", { name: /prepara ripristino/i })[0]!);
    expect(await screen.findByText(/restore\.sh/)).toBeInTheDocument();
    expect(screen.getByText(/arresto controllato/i)).toBeInTheDocument();
  });

  it("segnala quando il rollback dell'ultimo import non è disponibile, con il motivo", async () => {
    mockApi({
      "GET /system/status": () => ({
        body: {
          ...BASE_STATUS,
          last_import_batch: {
            ...BASE_STATUS.last_import_batch,
            can_rollback: false,
            rollback_blockers: ["esiste un batch più recente applicato"],
          },
        },
      }),
      "GET /system/backups": () => ({ body: { results: [] } }),
    });
    renderWithProviders(<DatabaseBackupPanel />);
    expect(await screen.findByText(/non disponibile/i)).toBeInTheDocument();
    expect(screen.getByText(/esiste un batch più recente applicato/)).toBeInTheDocument();
  });

  it("il reset ambiente è disattivato per default (ALLOW_TEST_RESET assente)", async () => {
    mockApi({
      "GET /system/status": () => ({ body: BASE_STATUS }),
      "GET /system/backups": () => ({ body: { results: [] } }),
    });
    renderWithProviders(<DatabaseBackupPanel />);
    expect(await screen.findByText(/non è disponibile in questo ambiente/i)).toBeInTheDocument();
    expect(screen.queryByText(/reset_test_environment/)).not.toBeInTheDocument();
  });

  it("con ALLOW_TEST_RESET mostra il comando operativo, mai un pulsante che lo esegue", async () => {
    mockApi({
      "GET /system/status": () => ({
        body: { ...BASE_STATUS, environment: { debug: true, allow_test_reset: true } },
      }),
      "GET /system/backups": () => ({ body: { results: [] } }),
    });
    renderWithProviders(<DatabaseBackupPanel />);
    expect(await screen.findByText(/reset_test_environment/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /reset/i })).not.toBeInTheDocument();
  });
});
