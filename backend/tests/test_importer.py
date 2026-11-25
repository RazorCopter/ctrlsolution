"""Import Excel: 15 progetti, anomalie IMP-xx, idempotenza, esiti intatti, audit."""

from __future__ import annotations

import datetime as dt
import shutil
import warnings
from collections import Counter

import openpyxl
import pytest

from assessments.models import ControlAssessment, TechnicalDebt, VerificationSession
from core.models import AdminAuditEvent
from importers.anomaly_report import write_anomaly_report
from importers.controlli_apply import ImportFutureAsOf, run_import
from imports.models import ImportAnomaly, ImportBatch
from projects.models import Project, ProjectControl
from registry.models import ChangeOffice, Person, Supplier

pytestmark = [pytest.mark.xlsx, pytest.mark.django_db]

OUTCOME = {
    "Conforme": "CONFORME",
    "Non conforme": "NON_CONFORME",
    "Da revisionare": "DA_REVISIONARE",
    "Non applicabile": "NON_APPLICABILE",
}


def snapshot() -> dict:
    return {
        "projects": Project.objects.count(),
        "sessions": VerificationSession.objects.count(),
        "assessments": ControlAssessment.objects.count(),
        "project_controls": ProjectControl.objects.count(),
        "offices": ChangeOffice.objects.count(),
        "suppliers": Supplier.objects.count(),
        "persons": Person.objects.count(),
        "debts": TechnicalDebt.objects.count(),
        "versions": sorted(Project.objects.values_list("version", flat=True)),
    }


def test_importa_15_progetti(imported):
    assert Project.objects.count() == 15
    assert imported.report["projects"] == 15
    assert Project.objects.filter(status="ATTIVO").count() == 15
    codes = list(Project.objects.order_by("code").values_list("code", flat=True))
    assert codes[0] == "SOL-2026-001" and codes[-1] == "SOL-2026-015"
    # sessioni: 30 importate (24 eseguite + 3 pianificate... verificato di seguito)
    sessions = Counter(VerificationSession.objects.values_list("status", flat=True))
    assert sessions == {"ESEGUITA": 27, "PIANIFICATA": 3}
    assert ControlAssessment.objects.count() == 30 * 15
    assert ProjectControl.objects.count() == 15 * 15
    assert all(p.catalog_version.code == "2026.1" for p in Project.objects.select_related("catalog_version"))


def test_sessioni_vuote_e_segnaposto_scartate(imported):
    by_sheet = {s["sheet"]: s for s in imported.report["sheets"]}
    assert by_sheet["8. Asset sede rete"]["sessions_imported"] == 1
    assert by_sheet["8. Asset sede rete"]["sessions_discarded"] == 8
    assert by_sheet["7. TARGET MARKET"]["sessions_imported"] == 1
    assert by_sheet["6. Adeguamenti bonifici"]["sessions_imported"] == 6


def test_esiti_originali_mai_modificati(imported, xlsx_path):
    """Ogni esito nel DB coincide con la cella dell'Excel (anche se la nota è incoerente)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    checked = 0
    for session in VerificationSession.objects.select_related("project"):
        ws = wb[session.project.legacy_sheet_name]
        for assessment in session.assessments.select_related("project_control__definition__key"):
            row = 6 + (assessment.project_control.definition.sort_order - 1)
            raw = ws.cell(row, session.legacy_column).value
            assert OUTCOME[raw.strip()] == assessment.outcome
            checked += 1
    assert checked == 450
    # esempio IMP-09: Doppio CR PRE-01 «Non è stato esportato il requisito» resta Conforme
    doppio = Project.objects.get(legacy_sheet_name="3. Gestione Doppio CR")
    a = ControlAssessment.objects.get(session__project=doppio, session__seq=1, project_control__definition__key__code="PRE-01")
    assert a.outcome == "CONFORME"


def test_anomalie_imp_01_16_presenti(imported):
    rules = Counter(ImportAnomaly.objects.values_list("rule", flat=True))
    for n in range(1, 17):
        assert rules[f"IMP-{n:02d}"] >= 1, f"IMP-{n:02d} mancante"
    assert "IMP-17" not in rules  # il template coincide col catalogo
    assert imported.batch.report["anomalies_total"] == ImportAnomaly.objects.count()


def test_anomalie_chiave(imported):
    def find(rule, sheet=None, contains=""):
        qs = ImportAnomaly.objects.filter(rule=rule, message__icontains=contains)
        return qs.filter(sheet=sheet) if sheet else qs

    # Q3: sessioni con esiti e data futura -> PIANIFICATA (IMP-03)
    pianificate = set(find("IMP-03").values_list("sheet", flat=True))
    assert pianificate == {"1. BCBS239 Profittability", "3. Gestione Doppio CR", "4. BCBS239 Operational Risk"}
    # Q3: OpRisk 26/11/2027 = probabile refuso 2026
    refuso = find("IMP-04", "4. BCBS239 Operational Risk").get()
    assert "2027" in refuso.message and "26/11/2026" in refuso.proposed_fix
    # Q1: «Di Salvo» -> Salvatore Angelo Di Salvo
    assert "Salvatore Angelo Di Salvo" in find("IMP-08").get().message
    # IMP-06: ufficio diverso header <-> sessioni (Doppio CR)
    assert find("IMP-06").get().sheet == "3. Gestione Doppio CR"
    # IMP-07: PM incoerente (EVA) e PM mancante
    assert find("IMP-07", "11.EVA(Pricing Ex Ante Crediti)", "≠").exists()
    assert find("IMP-07", "0. BCBS239 Risk", "mancante").exists()
    # IMP-09: esito preservato + proposta (es. Profittability PRE-02)
    assert find("IMP-09", "1. BCBS239 Profittability", "non si applica").exists()
    # IMP-12: debito #306234
    debt = TechnicalDebt.objects.get()
    assert debt.external_id == "#306234" and debt.project.name == "BCBS239 Profittability"
    assert debt.control_key.code == "AA-02"
    # IMP-16: colonna Esito orfana in Asset e Bonifici
    assert set(find("IMP-16").values_list("sheet", flat=True)) == {"8. Asset sede rete", "6. Adeguamenti bonifici"}
    # IMP-14: progetti «non ancora valutati»
    assert set(find("IMP-14").values_list("sheet", flat=True)) == {
        "7. TARGET MARKET", "8.APP FB AI", "12.Marketing Conversazionale"
    }


def test_anagrafiche_uffici_e_fornitori(imported):
    # 270 voci in Dati!C - 4 di rumore (Da valorizzare sempre, Test_Uno, Test_ARK, External)
    # - 2 duplicati dopo la normalizzazione ("Fornitore X - Y" ~ "Fornitore - X - Y")
    assert ChangeOffice.objects.count() == 264
    assert ChangeOffice.objects.filter(kind="FORNITORE").count() == 173
    assert ImportAnomaly.objects.filter(rule="IMP-15", message__startswith="Voci duplicate").exists()
    assert not ChangeOffice.objects.filter(name__istartswith="Test_").exists()
    assert not ChangeOffice.objects.filter(name="Da valorizzare sempre").exists()
    assert not ChangeOffice.objects.filter(name__regex=r"\s$").exists()
    assert ChangeOffice.objects.filter(kind="FORNITORE", supplier__isnull=True).count() == 0
    # quasi-duplicati proposti per merge ma NON uniti
    assert ChangeOffice.objects.filter(name="Core Banking e Regulatory").exists()
    assert ChangeOffice.objects.filter(name="Gestione Core Banking & Regulatory").exists()
    assert ImportAnomaly.objects.filter(rule="IMP-15", severity="WARNING").count() == 3


def test_persone_e_architetti(imported):
    names = set(Person.objects.filter(kind="ARCHITETTO").values_list("full_name", flat=True))
    assert names == {
        "Fabio Borsotti", "Gianvito Bleve", "Nadia Barulli", "Gabriele Cataldo", "Salvatore Angelo Di Salvo",
    }
    # PM normalizzati in Title Case
    pms = set(Person.objects.filter(kind="PM").values_list("full_name", flat=True))
    assert {"Giulia Caco", "Francesco Battaglia", "Fabio Rossi", "Valentina Mannù"} <= pms
    assert "Pippo Pasticio" not in pms
    di_salvo = Project.objects.get(legacy_sheet_name="6. Adeguamenti bonifici").owner
    assert di_salvo.first_name == "Salvatore Angelo" and di_salvo.last_name == "Di Salvo"
    assert not di_salvo.has_usable_password()


def test_ufficio_pm_dalla_sessione_non_dall_header(imported):
    doppio = Project.objects.get(legacy_sheet_name="3. Gestione Doppio CR")
    assert doppio.change_office.name == "Data & BI"  # header: Access Identity e Amministrazione Rete
    eva = Project.objects.get(legacy_sheet_name="11.EVA(Pricing Ex Ante Crediti)")
    assert eva.pm.full_name == "Daila Bertuzzi"  # header: Francesco Battaglia
    risk = Project.objects.get(legacy_sheet_name="0. BCBS239 Risk")
    assert risk.pm is None


def test_idempotente_reimport_identico(xlsx_path, as_of, imported):
    before = snapshot()
    again = run_import(xlsx_path, as_of=as_of)
    assert snapshot() == before
    assert again.report["counters"] == {"projects_unchanged": 15}
    assert ImportBatch.objects.filter(status="APPLIED").count() == 2


def test_reimport_aggiorna_senza_duplicare(xlsx_path, as_of, imported, tmp_path):
    modified = tmp_path / "ControlliSolution_modificato.xlsx"
    shutil.copy(xlsx_path, modified)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = openpyxl.load_workbook(modified)
    ws = wb["5. BCBS239 Segnaletico"]
    ws["F20"] = "Conforme"  # RES-02, esito della S2: era «Non applicabile» in S2
    wb.save(modified)

    before = snapshot()
    result = run_import(modified, as_of=as_of)
    after = snapshot()
    assert result.report["counters"]["projects_updated"] == 1
    assert result.report["counters"]["projects_unchanged"] == 14
    for key in ("projects", "sessions", "assessments", "project_controls", "offices", "debts"):
        assert after[key] == before[key]
    a = ControlAssessment.objects.get(
        session__project__legacy_sheet_name="5. BCBS239 Segnaletico",
        session__legacy_column=6,
        project_control__definition__key__code="RES-02",
    )
    assert a.outcome == "CONFORME"
    assert Project.objects.get(legacy_sheet_name="5. BCBS239 Segnaletico").code == "SOL-2026-006"


def test_reimport_sessione_rimossa_diventa_annullata(xlsx_path, as_of, imported, tmp_path):
    modified = tmp_path / "senza_s4.xlsx"
    shutil.copy(xlsx_path, modified)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = openpyxl.load_workbook(modified)
    ws = wb["1. BCBS239 Profittability"]
    for row in range(2, 21):
        ws.cell(row, 10).value = None  # svuota esiti della S4 (colonna J)
    wb.save(modified)
    run_import(modified, as_of=as_of)
    s4 = VerificationSession.objects.get(project__legacy_sheet_name="1. BCBS239 Profittability", legacy_column=10)
    assert s4.status == "ANNULLATA"


def test_dry_run_non_scrive(db, xlsx_path, as_of):
    result = run_import(xlsx_path, as_of=as_of, dry_run=True)
    assert result.dry_run and result.batch is None
    assert result.report["counters"]["projects_created"] == 15
    assert Project.objects.count() == 0
    assert ChangeOffice.objects.count() == 0
    assert ImportBatch.objects.count() == 0
    assert ImportAnomaly.objects.count() == 0
    assert result.report["anomalies_total"] >= 70


def test_as_of_nel_futuro_rifiutato(db, xlsx_path):
    with pytest.raises(ImportFutureAsOf):
        run_import(xlsx_path, as_of=dt.date.today() + dt.timedelta(days=1))


def test_as_of_precedente_sposta_sessioni_a_pianificate(db, xlsx_path):
    """Con as_of = 30/09 le sessioni successive diventano PIANIFICATE (nessuna eseguita futura)."""
    run_import(xlsx_path, as_of=dt.date(2026, 9, 30))
    assert not VerificationSession.objects.filter(
        status="ESEGUITA", executed_date__gt=dt.date(2026, 9, 30)
    ).exists()
    assert VerificationSession.objects.filter(status="PIANIFICATA").count() > 3


def test_audit_batch_e_history(imported):
    event = AdminAuditEvent.objects.get(action="import.apply")
    assert event.details["sha256"] == imported.content_hash
    assert event.details["counters"]["projects_created"] == 15
    batch = ImportBatch.objects.get()
    assert batch.status == "APPLIED" and batch.content_hash == imported.content_hash
    project = Project.objects.first()
    assert project.history.count() >= 1  # django-simple-history su ogni modello
    assert VerificationSession.history.count() == 30
    assert ControlAssessment.history.count() >= 450


def test_decisioni_anomalie_riportate_sul_reimport(xlsx_path, as_of, imported, users):
    anomaly = ImportAnomaly.objects.filter(rule="IMP-08").get()
    anomaly.decision = "ACCETTA"
    anomaly.decision_note = "Confermato da Q1"
    anomaly.decided_by = users["lead_solution"]
    anomaly.save()
    run_import(xlsx_path, as_of=as_of)
    newest = ImportAnomaly.objects.filter(rule="IMP-08").order_by("-created_at").first()
    assert newest.batch != anomaly.batch
    assert newest.decision == "ACCETTA" and newest.decision_note == "Confermato da Q1"


def test_report_excel_anomalie(imported, tmp_path):
    out = write_anomaly_report(ImportAnomaly.objects.all(), tmp_path / "anomalie.xlsx")
    ws = openpyxl.load_workbook(out)["Anomalie"]
    assert ws.max_row == ImportAnomaly.objects.count() + 1
    assert [c.value for c in ws[1]][:5] == ["Regola", "Gravità", "Sheet", "Cella", "Messaggio"]


def test_comando_management_dry_run(db, xlsx_path, as_of, capsys):
    from django.core.management import call_command

    call_command("import_controlli_xlsx", str(xlsx_path), "--dry-run", "--as-of", as_of.isoformat())
    out = capsys.readouterr().out
    assert "SIMULAZIONE" in out and "Progetti nel file: 15" in out
    assert Project.objects.count() == 0
