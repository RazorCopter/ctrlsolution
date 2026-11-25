"""Indice di Aderenza Architetturale (IAA) calcolato sul DB (Discovery §4, §5.4, R1).

    IAA = #Conforme / (#Controlli - #Non applicabile)

calcolato sull'**ultima sessione ESEGUITA** con data <= as_of (R1: le sessioni pianificate non
contano mai). *Da revisionare* e *Non conforme* valgono come non conformi (continuità con
Power BI). Qui solo il nucleo del calcolo, usato dal gate M1; dashboard e trend sono M3.
"""

from __future__ import annotations

import datetime as dt
from collections import defaultdict
from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal

from assessments.models import ControlAssessment, Outcome, VerificationSession
from projects.models import Project

HUNDRED = Decimal(100)
TWO_PLACES = Decimal("0.01")


def pct(ratio: Decimal | None) -> Decimal | None:
    """Rapporto 0..1 -> percentuale con 2 decimali (arrotondamento commerciale)."""
    if ratio is None:
        return None
    return (ratio * HUNDRED).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def last_executed_session(project: Project, as_of: dt.date | None = None) -> VerificationSession | None:
    as_of = as_of or dt.date.today()
    return (
        VerificationSession.objects.filter(
            project=project,
            status=VerificationSession.Status.ESEGUITA,
            executed_date__lte=as_of,
        )
        .order_by("-executed_date", "-seq")
        .first()
    )


def session_iaa(session: VerificationSession | None) -> Decimal | None:
    """IAA di una sessione come rapporto 0..1 (None se nessun controllo applicabile)."""
    if session is None:
        return None
    outcomes = list(
        ControlAssessment.objects.filter(session=session).values_list("outcome", flat=True)
    )
    applicable = len(outcomes) - outcomes.count(Outcome.NON_APPLICABILE)
    if applicable <= 0:
        return None
    return Decimal(outcomes.count(Outcome.CONFORME)) / Decimal(applicable)


def project_iaa(project: Project, as_of: dt.date | None = None) -> Decimal | None:
    return session_iaa(last_executed_session(project, as_of))


def portfolio_iaa(projects: Iterable[Project], as_of: dt.date | None = None) -> Decimal | None:
    """IAA banca: media semplice degli IAA dei progetti (come Power BI)."""
    values = [v for v in (project_iaa(p, as_of) for p in projects) if v is not None]
    if not values:
        return None
    return sum(values, Decimal(0)) / Decimal(len(values))


def iaa_by_office(
    projects: Iterable[Project], as_of: dt.date | None = None
) -> dict[str, Decimal]:
    """Media degli IAA progetto per Ufficio Change (ufficio dell'ultima sessione eseguita)."""
    buckets: dict[str, list[Decimal]] = defaultdict(list)
    for project in projects:
        session = last_executed_session(project, as_of)
        value = session_iaa(session)
        if session is None or value is None:
            continue
        office = session.change_office_snapshot or project.change_office
        buckets[office.name if office else "(senza ufficio)"].append(value)
    return {
        name: sum(values, Decimal(0)) / Decimal(len(values)) for name, values in buckets.items()
    }


def evaluation_completeness(session: VerificationSession | None) -> Decimal | None:
    """KPI "completezza valutazione" (Q4): quota di controlli con esito diverso da Da revisionare.

    Non modifica l'IAA ufficiale: serve a distinguere i progetti "non ancora valutati"
    (14/15 *Da revisionare*, IAA 6,67%) da quelli davvero non conformi.
    """
    if session is None:
        return None
    outcomes = list(
        ControlAssessment.objects.filter(session=session).values_list("outcome", flat=True)
    )
    if not outcomes:
        return None
    evaluated = len(outcomes) - outcomes.count(Outcome.DA_REVISIONARE)
    return Decimal(evaluated) / Decimal(len(outcomes))
