import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api";

import { AuditPage } from "../AuditPage";

function renderAudit() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <AuditPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("AuditPage", () => {
  afterEach(() => vi.restoreAllMocks());

  it("mostra gli eventi e applica i filtri per utente e periodo", async () => {
    const getSpy = vi.spyOn(api, "get").mockImplementation((path: string) => {
      if (path === "/admin/users") {
        return Promise.resolve({
          results: [{ id: 7, username: "demo.architect", first_name: "Mario", last_name: "Rossi" }],
        });
      }
      return Promise.resolve({
        next: null,
        previous: null,
        results: [
          {
            id: 1,
            created_at: "2026-11-27T10:15:00Z",
            actor_id: 7,
            actor_username: "demo.architect",
            actor_name: "Mario Rossi",
            action: "project.created",
            target_type: "Project",
            target_id: "p1",
            target_label: "SOL-2026-001 Alfa",
            details: { status: "ATTIVO" },
          },
        ],
      });
    });

    const user = userEvent.setup();
    renderAudit();

    expect(await screen.findByText("Progetto censito")).toBeInTheDocument();
    expect(screen.getByText("SOL-2026-001 Alfa")).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText("Utente"), "7");
    await user.type(screen.getByLabelText("Dal"), "2026-11-01");
    await user.type(screen.getByLabelText("Al"), "2026-11-27");

    await waitFor(() =>
      expect(getSpy).toHaveBeenCalledWith("/admin/audit?user=7&from=2026-11-01&to=2026-11-27"),
    );
  });
});
