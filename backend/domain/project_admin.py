"""M5 B2.2: eliminazione/archiviazione di un progetto, riservata all'Admin applicativo.

Due azioni distinte, entrambe gated da `core.capabilities.PROJECTS_DELETE` (riservata, solo
Admin), entrambe auditate:

- **Eliminazione definitiva**: solo se il progetto non ha storico "protetto" (nessuna sessione
  eseguita, nessuna evidenza, nessun debito/Board/richiesta di chiusura, nessun report
  generato). `ReportSnapshot.project` è `PROTECT` a livello di DB (M4): anche in presenza di un
  bug applicativo, un progetto con almeno un report non può comunque essere cancellato.
- **Archiviazione reversibile**: per i progetti con storico da conservare. Il progetto esce dalle
  viste operative e dai KPI correnti (`domain/kpi.py`), ma resta leggibile per chi lo cerca
  esplicitamente; i PDF già emessi non cambiano (lo snapshot è immutabile, M4). Imposta
  `managed_in_app=True`: il re-import da Excel (IL-012) lo ignora già per questo motivo, quindi
  non lo riattiva né lo ricrea silenziosamente.
"""

from __future__ import annotations

from typing import Any

from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.utils import timezone

from assessments.models import (
    BoardDecision,
    ControlAssessment,
    Evidence,
    TechnicalDebt,
    VerificationSession,
)
from core.exceptions import RuleViolation
from core.models import AdminAuditEvent
from projects.models import Project


def _user_name(user: Any) -> str:
    return (getattr(user, "get_full_name", lambda: "")() or getattr(user, "username", "")).strip()


def deletion_blockers(project: Project) -> list[str]:
    """Elenco leggibile dei motivi per cui il progetto NON è eliminabile definitivamente."""
    blockers: list[str] = []

    executed = VerificationSession.objects.filter(
        project=project, status=VerificationSession.Status.ESEGUITA
    ).count()
    if executed:
        blockers.append(f"{executed} sessione/i eseguita/e (storico di verifica)")

    evidences = Evidence.objects.filter(assessment__session__project=project).count()
    if evidences:
        blockers.append(f"{evidences} evidenza/e caricata/e")

    debts = TechnicalDebt.objects.filter(project=project).count()
    if debts:
        blockers.append(f"{debts} debito/i tecnico/i")

    boards = BoardDecision.objects.filter(project=project).count()
    if boards:
        blockers.append(f"{boards} decisione/i Board")

    try:
        has_closure = project.closure is not None
    except ObjectDoesNotExist:
        has_closure = False
    if has_closure:
        blockers.append("richiesta di chiusura registrata")

    reports = project.report_snapshots.count() if hasattr(project, "report_snapshots") else 0
    if reports:
        blockers.append(f"{reports} report generato/i (PDF)")

    return blockers


def can_delete(project: Project) -> bool:
    return not deletion_blockers(project)


@transaction.atomic
def hard_delete_project(project: Project, *, user: Any, reason: str) -> None:
    """Elimina definitivamente un progetto senza storico protetto. Vedi `deletion_blockers`."""
    if len(reason.strip()) < 5:
        raise RuleViolation("ADM", "Indica il motivo dell'eliminazione (almeno 5 caratteri).", field="reason")
    blockers = deletion_blockers(project)
    if blockers:
        raise RuleViolation(
            "ADM",
            "Il progetto non è eliminabile definitivamente: " + "; ".join(blockers) + ". "
            "Usa l'archiviazione per conservarne la storia.",
        )

    code, name, office = project.code, project.name, getattr(project.change_office, "name", None)
    AdminAuditEvent.record(
        "project.deleted",
        "Project",
        project.pk,
        code,
        {"name": name, "change_office": office, "reason": reason.strip()},
        actor=user,
    )
    # `ControlAssessment.project_control` è PROTECT: senza questo, un `project.delete()` diretto
    # fallisce con ProtectedError anche se le sessioni che le contengono vengono comunque
    # cancellate nella stessa cascata (PROTECT di Django non considera la cascata simultanea).
    # Nessuno dei blocker sopra può essere vero qui (nessuna sessione ESEGUITA = nessun esito
    # reale da conservare): questi sono solo gli esiti di bozza della sessione 1 pianificata.
    ControlAssessment.objects.filter(session__project=project).delete()
    project.delete()


@transaction.atomic
def archive_project(project: Project, *, user: Any, reason: str) -> Project:
    if len(reason.strip()) < 5:
        raise RuleViolation("ADM", "Indica il motivo dell'archiviazione (almeno 5 caratteri).", field="reason")
    if project.archived:
        return project
    project.archived = True
    project.archived_at = timezone.now()
    project.archived_reason = reason.strip()
    project.archived_by_username = getattr(user, "username", "") or ""
    project.archived_by_name = _user_name(user)
    project.managed_in_app = True  # IL-012: il re-import non lo riattiva né lo ricrea (già skippato)
    project.save(
        update_fields=[
            "archived", "archived_at", "archived_reason", "archived_by_username",
            "archived_by_name", "managed_in_app", "updated_at",
        ]
    )  # fmt: skip
    AdminAuditEvent.record(
        "project.archived", "Project", project.pk, project.code, {"reason": reason.strip()}, actor=user
    )
    return project


@transaction.atomic
def unarchive_project(project: Project, *, user: Any) -> Project:
    if not project.archived:
        return project
    project.archived = False
    project.archived_at = None
    project.archived_reason = ""
    project.archived_by_username = ""
    project.archived_by_name = ""
    project.save(
        update_fields=[
            "archived", "archived_at", "archived_reason", "archived_by_username",
            "archived_by_name", "updated_at",
        ]
    )  # fmt: skip
    AdminAuditEvent.record("project.unarchived", "Project", project.pk, project.code, {}, actor=user)
    return project
