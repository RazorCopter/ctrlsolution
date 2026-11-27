import { useSession } from "@/features/auth/session";
import { BoardPanel, DebtsPanel, SchedulePanel } from "@/features/governance/GovernancePanels";
import { CAPABILITIES, hasCapability } from "@/lib/permissions";

import { SectionCard } from "./ui";
import type { ProjectDetail } from "./types";

/** Tab «Debiti & Board» del progetto: scadenzario, debiti tecnici, decisioni del Board. */
export function ProjectGovernanceTab({ project }: { project: ProjectDetail }) {
  const { session } = useSession();
  const mine = project.can_edit || project.can_execute;
  return (
    <div className="space-y-6">
      <SectionCard title="Scadenzario dei rientri">
        <SchedulePanel projectId={project.id} />
      </SectionCard>
      <SectionCard title="Debiti tecnici">
        <DebtsPanel
          projectId={project.id}
          canManage={mine && hasCapability(session, CAPABILITIES.MANAGE_DEBTS)}
          project={project}
        />
      </SectionCard>
      <SectionCard title="Decisioni Board">
        <BoardPanel
          projectId={project.id}
          canDecide={hasCapability(session, CAPABILITIES.DECIDE_BOARD)}
        />
      </SectionCard>
    </div>
  );
}
