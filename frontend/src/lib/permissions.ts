import type { Session } from "@/features/auth/session";

/** Capability canoniche, specchio di `backend/core/capabilities.py` (Discovery §5.2). */
export const CAPABILITIES = {
  PORTFOLIO_READ: "portfolio.read",
  CREATE_PROJECTS: "projects.create",
  EDIT_OWN_PROJECTS: "projects.edit_own",
  EDIT_ANY_PROJECT: "projects.edit_any",
  EXECUTE_OWN_SESSIONS: "sessions.execute_own",
  MANAGE_DEBTS: "debts.manage",
  RECORD_BOARD: "board.record",
  DECIDE_BOARD: "board.decide",
  REQUEST_CLOSURE: "closure.request",
  APPROVE_CLOSURE: "closure.approve",
  MANAGE_CATALOG: "catalog.manage",
  GENERATE_REPORTS: "reports.generate",
  EXPORT_DATA: "exports.run",
  MANAGE_REGISTRY: "registry.manage",
  RUN_IMPORTS: "imports.run",
  MANAGE_USERS: "users.manage",
  MANAGE_PRIVILEGES: "privileges.manage",
  PROJECTS_DELETE: "projects.delete",
  MANAGE_BACKUPS: "backups.manage",
} as const;

export type Capability = (typeof CAPABILITIES)[keyof typeof CAPABILITIES];

/** La GUI usa le capability di sessione solo per visibilità/abilitazione: l'enforcement è nel backend. */
export function hasCapability(session: Session | null, capability: Capability): boolean {
  return session?.capabilities.includes(capability) ?? false;
}

export const canReadPortfolio = (s: Session | null) =>
  hasCapability(s, CAPABILITIES.PORTFOLIO_READ);
export const canManageRegistry = (s: Session | null) =>
  hasCapability(s, CAPABILITIES.MANAGE_REGISTRY);
export const canManageCatalog = (s: Session | null) =>
  hasCapability(s, CAPABILITIES.MANAGE_CATALOG);
export const canRunImports = (s: Session | null) => hasCapability(s, CAPABILITIES.RUN_IMPORTS);
export const canManageUsers = (s: Session | null) => hasCapability(s, CAPABILITIES.MANAGE_USERS);
export const canAdminister = (s: Session | null) =>
  hasCapability(s, CAPABILITIES.MANAGE_PRIVILEGES);
export const canCreateProjects = (s: Session | null) =>
  hasCapability(s, CAPABILITIES.CREATE_PROJECTS);
export const canEditAnyProject = (s: Session | null) =>
  hasCapability(s, CAPABILITIES.EDIT_ANY_PROJECT);
export const canExecuteSessions = (s: Session | null) =>
  hasCapability(s, CAPABILITIES.EXECUTE_OWN_SESSIONS);
export const canDecideBoard = (s: Session | null) => hasCapability(s, CAPABILITIES.DECIDE_BOARD);
export const canGenerateReports = (s: Session | null) =>
  hasCapability(s, CAPABILITIES.GENERATE_REPORTS);
export const canDeleteProjects = (s: Session | null) =>
  hasCapability(s, CAPABILITIES.PROJECTS_DELETE);
export const canManageBackups = (s: Session | null) =>
  hasCapability(s, CAPABILITIES.MANAGE_BACKUPS);
