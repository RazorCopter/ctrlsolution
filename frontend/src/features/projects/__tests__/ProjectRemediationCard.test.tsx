import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api";

import { ProjectRemediationCard } from "../ProjectRemediationCard";
import { missingProjectFields } from "../remediation";
import type { ProjectDetail } from "../types";

vi.mock("@/features/auth/session", () => ({
  useSession: () => ({
    status: "authenticated",
    session: {
      id: 5,
      username: "demo.lead",
      full_name: "Lead Demo",
      email: "",
      roles: ["lead_solution"],
      capabilities: ["projects.edit_any", "sessions.execute_own"],
      is_admin: false,
      can_write: true,
    },
    signIn: vi.fn(),
    signOut: vi.fn(),
    refresh: vi.fn(),
  }),
}));

function makeProject(overrides: Partial<ProjectDetail> = {}): ProjectDetail {
  return {
    id: "proj-1",
    code: "SOL-2026-001",
    demand_id: "",
    name: "Progetto Alfa",
    description: "",
    type: "BUSINESS",
    status: "ATTIVO",
    change_office: "off-1",
    change_office_name: "Data & BI",
    pm: "pm-1",
    pm_name: "Anna Bianchi",
    owner: 5,
    owner_name: "Mario Rossi",
    catalog_version: "cat-1",
    catalog_version_code: "2026.1",
    legacy_sheet_name: "Alfa",
    managed_in_app: false,
    start_date: null,
    golive_planned_date: "2026-12-20",
    end_planned_date: null,
    next_verification: { date: "2026-12-10", state: "OK" },
    last_verification_date: "2026-11-10",
    sessions_executed: 1,
    archived: false,
    archived_at: null,
    archived_reason: "",
    co_architects: [],
    suppliers: [],
    links: [],
    controls: [],
    iaa: "80.00",
    last_session: null,
    can_edit: true,
    can_execute: true,
    can_delete: false,
    delete_blockers: [],
    closure: null,
    version: 3,
    ...overrides,
  };
}

function renderCard(project: ProjectDetail, onSuccess = vi.fn()) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <ProjectRemediationCard project={project} onSuccess={onSuccess} />
    </QueryClientProvider>,
  );
}

describe("ProjectRemediationCard", () => {
  afterEach(() => vi.restoreAllMocks());

  it("identifica solo i campi obbligatori mancanti e ignora progetti completi o chiusi", () => {
    expect(missingProjectFields(makeProject())).toEqual([]);
    expect(
      missingProjectFields(makeProject({ status: "CHIUSO", golive_planned_date: null, pm: null })),
    ).toEqual([]);
    expect(
      missingProjectFields(makeProject({ archived: true, golive_planned_date: null })),
    ).toEqual([]);
    expect(
      missingProjectFields(
        makeProject({
          type: "",
          golive_planned_date: null,
          next_verification: { date: null, state: "MANCANTE" },
        }),
      ),
    ).toEqual(["type", "golive_planned_date", "next_verification"]);
  });

  it("mostra solo i campi mancanti e invia PATCH + plan-batch al salvataggio", async () => {
    vi.spyOn(api, "get").mockResolvedValue([]);
    const patchSpy = vi.spyOn(api, "patch").mockResolvedValue(makeProject());
    const postSpy = vi.spyOn(api, "post").mockResolvedValue({
      results: [{ project: "proj-1", ok: true, error: null }],
    });
    const onSuccess = vi.fn();

    renderCard(
      makeProject({
        type: "",
        golive_planned_date: null,
        next_verification: { date: null, state: "MANCANTE" },
      }),
      onSuccess,
    );

    expect(screen.getByTestId("project-remediation")).toBeInTheDocument();
    expect(screen.getByLabelText("Tipologia")).toBeInTheDocument();
    expect(screen.getByLabelText("Data di go-live prevista")).toBeInTheDocument();
    expect(screen.getByLabelText("Prossima verifica pianificata")).toBeInTheDocument();
    expect(screen.queryByLabelText("Project Manager")).not.toBeInTheDocument();

    const user = userEvent.setup();
    await user.selectOptions(screen.getByLabelText("Tipologia"), "BUSINESS");
    await user.type(screen.getByLabelText("Data di go-live prevista"), "2026-12-30");
    await user.click(screen.getByRole("button", { name: /Salva e bonifica/i }));

    await waitFor(() => expect(patchSpy).toHaveBeenCalledTimes(1));
    expect(patchSpy).toHaveBeenCalledWith("/projects/proj-1", {
      type: "BUSINESS",
      golive_planned_date: "2026-12-30",
      expected_version: 3,
    });
    expect(postSpy).toHaveBeenCalledTimes(1);
    const [postUrl, postBody] = postSpy.mock.calls[0] as [
      string,
      { items: { project: string; planned_date: string }[] },
    ];
    expect(postUrl).toBe("/projects/plan-batch");
    expect(postBody.items).toHaveLength(1);
    expect(postBody.items[0]?.project).toBe("proj-1");
    expect(postBody.items[0]?.planned_date).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    await waitFor(() => expect(onSuccess).toHaveBeenCalledTimes(1));
  });
});
