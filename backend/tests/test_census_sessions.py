"""Test di dominio M2a: censimento e sessioni (R1, R2, R3, R7) senza passare dall'API."""

from __future__ import annotations

import datetime as dt

import pytest

from assessments.models import ControlAssessment, Outcome, VerificationSession
from core.exceptions import RuleViolation, StaleResource
from core.models import AdminAuditEvent
from domain import census, governance
from domain import sessions as sd
from projects.models import Project, ProjectControl

pytestmark = pytest.mark.django_db

D = dt.timedelta


def by_code(session: VerificationSession) -> dict[str, ControlAssessment]:
    return {
        a.project_control.definition.key.code: a
        for a in session.assessments.select_related("project_control__definition__key")
    }


def first_session(project: Project) -> VerificationSession:
    return project.sessions.get(seq=1)


def satisfy_r4(session, today):
    """Dà una traccia di governo ai non conformi (R4), perché questi test non riguardano R4."""
    for a in by_code(session).values():
        if a.outcome != Outcome.NON_CONFORME:
            continue
        if a.project_control.definition.priority == "BLOCCANTE":
            governance.escalate(a)
        else:
            a.due_date = today + D(days=30)
            a.save()


def run_first_session(project, today, outcomes=None, next_in=30):
    """Compila ed esegue la prima sessione; restituisce (eseguita, successiva)."""
    session = first_session(project)
    items = [
        {"id": a.pk, "outcome": outcome, "note": f"nota {code}"}
        for code, a in by_code(session).items()
        if (outcome := (outcomes or {}).get(code))
    ]
    sd.save_assessments(session, items)
    satisfy_r4(session, today)
    return sd.execute_session(
        session, executed_date=today, next_verification_date=today + D(days=next_in), on=today
    )


# ── Censimento ─────────────────────────────────────────────────────────────


def test_censimento_crea_progetto_attivo_con_prima_sessione(project, today):
    assert project.code == f"SOL-{today.year}-001"
    assert project.status == Project.Status.ATTIVO and project.managed_in_app
    assert project.controls.count() == 15 and project.links.count() == 1
    session = first_session(project)
    assert session.status == "PIANIFICATA" and session.planned_date == today + D(days=14)
    assert session.copied_from is None and session.architect == project.owner
    outcomes = {code: a.outcome for code, a in by_code(session).items()}
    assert outcomes["RES-01"] == outcomes["RES-02"] == Outcome.NON_APPLICABILE
    assert sum(o == Outcome.DA_REVISIONARE for o in outcomes.values()) == 13
    # il motivo del censimento diventa la nota dell'esito NA (R7)
    assert by_code(session)["RES-01"].note == "Nessun nuovo carico"
    assert AdminAuditEvent.objects.filter(action="project.created").exists()


def test_codice_progetto_progressivo(census_data, today):
    first = census.create_project(census_data())
    second = census.create_project(census_data(name="Secondo"))
    assert (first.code, second.code) == (f"SOL-{today.year}-001", f"SOL-{today.year}-002")


@pytest.mark.parametrize("delta", [None, -1])
def test_r3_censimento_richiede_prima_verifica_non_passata(census_data, today, delta):
    data = census_data(first_verification_date=None if delta is None else today + D(days=delta))
    with pytest.raises(RuleViolation) as exc:
        census.create_project(data)
    assert exc.value.error_code == "regola-r3"
    assert Project.objects.count() == 0  # nessun residuo: la creazione è atomica


def test_r7_censimento_na_senza_motivo(census_data):
    na = census_data()["controls"][0]
    with pytest.raises(RuleViolation) as exc:
        census.create_project(census_data(controls=[{**na, "na_reason": "  "}]))
    assert exc.value.error_code == "regola-r7" and "RES-01" in str(exc.value.detail)
    assert Project.objects.count() == 0


def test_censimento_date_incoerenti(census_data, today):
    with pytest.raises(RuleViolation):
        census.create_project(census_data(start_date=today + D(days=10), golive_planned_date=today))


def test_censimento_solo_su_catalogo_pubblicato(census_data):
    from catalog.models import CatalogVersion

    draft = CatalogVersion.objects.create(code="2026.9")
    with pytest.raises(RuleViolation) as exc:
        census.create_project(census_data(catalog_version=draft))
    assert exc.value.error_code == "regola-r6"


def test_censimento_vincolo_db_na_senza_motivo_resta(project):
    """La difesa a livello DB di R7 resta attiva sotto il dominio."""
    from django.db import IntegrityError, transaction

    control = project.controls.get(definition__key__code="AA-01")
    control.applicable, control.na_reason = False, ""
    with pytest.raises(IntegrityError), transaction.atomic():
        control.save()


# ── R7 sulle sessioni ──────────────────────────────────────────────────────


def test_r7_non_applicabile_richiede_nota_in_sessione(project, today):
    session = first_session(project)
    target = by_code(session)["AA-01"]
    with pytest.raises(RuleViolation) as exc:
        sd.save_assessments(session, [{"id": target.pk, "outcome": Outcome.NON_APPLICABILE, "note": " "}])
    assert exc.value.error_code == "regola-r7"
    target.refresh_from_db()
    assert target.outcome == Outcome.DA_REVISIONARE  # nulla salvato
    sd.save_assessments(
        session, [{"id": target.pk, "outcome": Outcome.NON_APPLICABILE, "note": "Fuori perimetro"}]
    )
    target.refresh_from_db()
    assert target.outcome == Outcome.NON_APPLICABILE


def test_r7_esecuzione_bloccata_se_na_senza_motivo(project, today):
    session = first_session(project)
    ControlAssessment.objects.filter(
        session=session, project_control__definition__key__code="AA-02"
    ).update(outcome=Outcome.NON_APPLICABILE, note="")  # stato incoerente (es. dati importati)
    with pytest.raises(RuleViolation) as exc:
        sd.execute_session(
            session, executed_date=today, next_verification_date=today + D(days=30), on=today
        )
    assert exc.value.error_code == "regola-r7" and "AA-02" in str(exc.value.detail)


# ── R2: copia-avanti e diff ────────────────────────────────────────────────


def test_r2_prima_sessione_senza_baseline_nessun_cambiamento(project):
    session = first_session(project)
    target = by_code(session)["AA-01"]
    sd.save_assessments(session, [{"id": target.pk, "outcome": Outcome.CONFORME}])
    target.refresh_from_db()
    assert target.outcome == Outcome.CONFORME and target.changed_vs_previous is False


def test_r2_copia_avanti_degli_esiti_alla_sessione_successiva(project, today):
    done, upcoming = run_first_session(
        project, today, {"AA-01": Outcome.CONFORME, "AA-02": Outcome.NON_CONFORME}
    )
    assert done.status == "ESEGUITA" and upcoming.status == "PIANIFICATA"
    assert upcoming.seq == 2 and upcoming.copied_from_id == done.pk
    assert upcoming.planned_date == today + D(days=30)
    copied = by_code(upcoming)
    assert copied["AA-01"].outcome == Outcome.CONFORME and copied["AA-01"].note == "nota AA-01"
    assert copied["AA-02"].outcome == Outcome.NON_CONFORME
    assert copied["RES-01"].outcome == Outcome.NON_APPLICABILE
    assert not any(a.changed_vs_previous for a in copied.values())  # appena copiata: nessun diff
    assert len(copied) == 15


def test_r2_changed_vs_previous_calcolato_al_salvataggio(project, today):
    _, upcoming = run_first_session(
        project, today, {"AA-01": Outcome.CONFORME, "AA-02": Outcome.NON_CONFORME}
    )
    rows = by_code(upcoming)
    sd.save_assessments(
        upcoming,
        [
            {"id": rows["AA-02"].pk, "outcome": Outcome.CONFORME},  # cambiato
            {"id": rows["AA-01"].pk, "note": "rivista", "outcome": Outcome.CONFORME},  # uguale
        ],
    )
    rows = by_code(upcoming)
    assert rows["AA-02"].changed_vs_previous is True
    assert rows["AA-01"].changed_vs_previous is False  # cambia solo la nota: non è un cambio di esito
    # tornando all'esito di partenza il marker sparisce
    sd.save_assessments(upcoming, [{"id": rows["AA-02"].pk, "outcome": Outcome.NON_CONFORME}])
    assert by_code(upcoming)["AA-02"].changed_vs_previous is False
    assert sd.baseline_outcomes(upcoming)[rows["AA-02"].project_control_id] == Outcome.NON_CONFORME


def test_r2_pianifica_dopo_annullamento_riparte_dall_ultima_eseguita(project, today):
    done, upcoming = run_first_session(project, today, {"AA-01": Outcome.CONFORME})
    sd.cancel_session(upcoming, on=today)
    again = sd.plan_session(project, today + D(days=45), on=today)
    assert again.seq == 3 and again.copied_from_id == done.pk
    assert by_code(again)["AA-01"].outcome == Outcome.CONFORME


def test_r2_una_sola_sessione_pianificata(project, today):
    with pytest.raises(RuleViolation) as exc:
        sd.plan_session(project, today + D(days=20), on=today)
    assert exc.value.error_code == "regola-r2"


def test_lock_ottimistico_sugli_esiti(project):
    session = first_session(project)
    target = by_code(session)["AA-01"]
    sd.save_assessments(
        session, [{"id": target.pk, "expected_version": target.version, "outcome": Outcome.CONFORME}]
    )
    with pytest.raises(StaleResource):
        sd.save_assessments(
            session,
            [{"id": target.pk, "expected_version": target.version, "outcome": Outcome.NON_CONFORME}],
        )


# ── R1 / R3: esecuzione e prossima verifica ────────────────────────────────


def test_r3_esecuzione_richiede_la_prossima_verifica(project, today):
    session = first_session(project)
    with pytest.raises(RuleViolation) as exc:
        sd.execute_session(session, executed_date=today, next_verification_date=None, on=today)
    assert exc.value.error_code == "regola-r3"
    session.refresh_from_db()
    assert session.status == "PIANIFICATA"


@pytest.mark.parametrize("offset", [-5, 0])
def test_r3_prossima_verifica_deve_essere_futura(project, today, offset):
    session = first_session(project)
    with pytest.raises(RuleViolation) as exc:
        sd.execute_session(
            session, executed_date=today, next_verification_date=today + D(days=offset), on=today
        )
    assert exc.value.error_code == "regola-r3"


def test_r1_non_si_esegue_nel_futuro(project, today):
    session = first_session(project)
    with pytest.raises(RuleViolation) as exc:
        sd.execute_session(
            session,
            executed_date=today + D(days=1),
            next_verification_date=today + D(days=60),
            on=today,
        )
    assert exc.value.error_code == "regola-r1"


def test_esecuzione_pianifica_automaticamente_la_prossima_e_soddisfa_r3(project, today):
    done, upcoming = run_first_session(project, today, next_in=21)
    assert done.next_verification_date == today + D(days=21)
    assert upcoming.planned_date == today + D(days=21)
    nxt = sd.next_verification(project, today)
    assert (nxt.state, nxt.date) == (sd.NEXT_OK, today + D(days=21))
    assert done.pm_snapshot == project.pm and done.change_office_snapshot == project.change_office


def test_sessione_eseguita_e_storicizzata(project, today):
    done, _ = run_first_session(project, today)
    target = by_code(done)["AA-01"]
    with pytest.raises(RuleViolation):
        sd.save_assessments(done, [{"id": target.pk, "outcome": Outcome.CONFORME}])
    with pytest.raises(RuleViolation):
        sd.update_session(done, summary="x")
    with pytest.raises(RuleViolation):
        sd.cancel_session(done)
    with pytest.raises(RuleViolation):  # nemmeno una seconda esecuzione
        sd.execute_session(
            done, executed_date=today, next_verification_date=today + D(days=9), on=today
        )


def test_r3_non_si_annulla_l_unica_verifica_di_un_progetto_attivo(project, today):
    session = first_session(project)
    with pytest.raises(RuleViolation) as exc:
        sd.cancel_session(session, on=today)
    assert exc.value.error_code == "regola-r3"
    session.refresh_from_db()
    assert session.status == "PIANIFICATA"


def test_r3_annullare_resta_possibile_se_la_data_di_prossima_verifica_e_valida(project, today):
    _, upcoming = run_first_session(project, today, next_in=30)
    sd.cancel_session(upcoming, on=today)
    # la data di prossima verifica della sessione eseguita copre ancora R3...
    assert sd.next_verification(project, today).state == sd.NEXT_OK
    # ...ma passato quel giorno il progetto risulta senza prossima verifica
    assert sd.next_verification(project, today + D(days=31)).state == sd.NEXT_MISSING


def test_ripianificare_non_nel_passato(project, today):
    session = first_session(project)
    with pytest.raises(RuleViolation):
        sd.update_session(session, planned_date=today - D(days=1), on=today)
    sd.update_session(session, planned_date=today + D(days=40), on=today)
    session.refresh_from_db()
    assert session.planned_date == today + D(days=40)


def test_stati_della_prossima_verifica(project, today):
    assert sd.next_verification(project, today).state == sd.NEXT_OK
    late = sd.next_verification(project, today + D(days=30))  # la pianificata è ormai passata
    assert late.state == sd.NEXT_OVERDUE and late.date == today + D(days=14)
    project.sessions.all().delete()
    assert sd.next_verification(project, today).state == sd.NEXT_MISSING
    project.status = Project.Status.SOSPESO
    assert sd.next_verification(project, today).state == sd.NEXT_NOT_REQUIRED


def test_attivazione_richiede_prossima_verifica_r3(registry):
    from catalog.models import CatalogVersion

    draft = Project.objects.create(
        code="SOL-2026-777", name="Bozza", catalog_version=CatalogVersion.objects.get(code="2026.1")
    )
    with pytest.raises(RuleViolation) as exc:
        sd.change_project_status(draft, Project.Status.ATTIVO)
    assert exc.value.error_code == "regola-r3"
    assert draft.status == Project.Status.BOZZA


def test_stato_chiuso_non_raggiungibile_da_qui(project):
    with pytest.raises(RuleViolation):
        sd.change_project_status(project, Project.Status.CHIUSO)
    sd.change_project_status(project, Project.Status.SOSPESO)
    assert project.status == Project.Status.SOSPESO


def test_progetto_sospeso_non_richiede_prossima_verifica(project, today):
    sd.change_project_status(project, Project.Status.SOSPESO)
    project.save()
    done, upcoming = sd.execute_session(
        first_session(project), executed_date=today, next_verification_date=None, on=today
    )
    assert done.status == "ESEGUITA" and upcoming is None


# ── IL-012: la prima scrittura segna il progetto come gestito in app ───────


def test_mark_managed_una_sola_volta_senza_toccare_la_versione(registry):
    from catalog.models import CatalogVersion

    project = Project.objects.create(
        code="SOL-2026-778", name="Importato", catalog_version=CatalogVersion.objects.get(code="2026.1")
    )
    assert project.managed_in_app is False
    version = project.version
    sd.mark_managed(project)
    sd.mark_managed(project)
    project.refresh_from_db()
    assert project.managed_in_app is True and project.version == version
    assert AdminAuditEvent.objects.filter(action="project.managed_in_app").count() == 1


def test_ogni_scrittura_di_sessione_segna_il_progetto(project, today):
    Project.objects.filter(pk=project.pk).update(managed_in_app=False)
    project.managed_in_app = False  # la sessione condivide l'istanza in memoria
    session = first_session(project)
    sd.update_session(session, summary="note", on=today)
    project.refresh_from_db()
    assert project.managed_in_app is True


def test_controlli_del_progetto_coprono_tutto_il_catalogo(project):
    assert ProjectControl.objects.filter(project=project).count() == 15
    assert ProjectControl.objects.filter(project=project, applicable=False).count() == 2
