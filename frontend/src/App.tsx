import { useEffect, useState } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { useTranslation } from "react-i18next";

import { AppShell } from "@/components/AppShell";
import { CommandPalette } from "@/components/CommandPalette";
import { LoginPage } from "@/features/auth/LoginPage";
import { SessionExpiredDialog } from "@/features/auth/SessionExpiredDialog";
import { useSession } from "@/features/auth/session";
import { AdminPage } from "@/features/admin/AdminPage";
import { AuditPage } from "@/features/admin/AuditPage";
import { CatalogPage } from "@/features/catalog/CatalogPage";
import { GovernancePage } from "@/features/governance/GovernancePage";
import { HomePage } from "@/features/dashboard/HomePage";
import { ImportPage } from "@/features/imports/ImportPage";
import { EditProjectPage } from "@/features/projects/EditProjectPage";
import { ReportsPage } from "@/features/reports/ReportsPage";
import { ProjectDetailPage } from "@/features/projects/ProjectDetailPage";
import { ProjectsPage } from "@/features/projects/ProjectsPage";
import { SessionPage } from "@/features/projects/SessionPage";
import { ProjectWizardPage } from "@/features/projects/wizard/ProjectWizardPage";
import { RegistryPage } from "@/features/registry/RegistryPage";
import {
  canAdminister,
  canCreateProjects,
  canGenerateReports,
  canRunImports,
} from "@/lib/permissions";

export default function App() {
  const { status, session } = useSession();
  const { t } = useTranslation();
  const [paletteOpen, setPaletteOpen] = useState(false);

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen((open) => !open);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  if (status === "loading") {
    return (
      <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
        {t("app.loading")}
      </div>
    );
  }

  if (status === "anonymous") {
    return <LoginPage />;
  }

  return (
    <>
      <Routes>
        <Route element={<AppShell onOpenCommandPalette={() => setPaletteOpen(true)} />}>
          <Route path="/" element={<HomePage />} />
          <Route path="/progetti" element={<ProjectsPage />} />
          <Route
            path="/progetti/nuovo"
            element={
              canCreateProjects(session) ? (
                <ProjectWizardPage />
              ) : (
                <Navigate to="/progetti" replace />
              )
            }
          />
          <Route path="/progetti/:projectId" element={<ProjectDetailPage />} />
          <Route path="/progetti/:projectId/modifica" element={<EditProjectPage />} />
          <Route path="/progetti/:projectId/sessioni/:sessionId" element={<SessionPage />} />
          <Route path="/debiti" element={<GovernancePage />} />
          <Route
            path="/report"
            element={canGenerateReports(session) ? <ReportsPage /> : <Navigate to="/" replace />}
          />
          <Route path="/catalogo" element={<CatalogPage />} />
          <Route path="/anagrafiche" element={<RegistryPage />} />
          <Route
            path="/import"
            element={canRunImports(session) ? <ImportPage /> : <Navigate to="/" replace />}
          />
          <Route
            path="/audit"
            element={session?.is_admin ? <AuditPage /> : <Navigate to="/" replace />}
          />
          <Route
            path="/amministrazione"
            element={canAdminister(session) ? <AdminPage /> : <Navigate to="/" replace />}
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
      <CommandPalette open={paletteOpen} onOpenChange={setPaletteOpen} />
      <SessionExpiredDialog />
    </>
  );
}
