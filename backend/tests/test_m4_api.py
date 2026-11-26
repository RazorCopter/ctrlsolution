"""M4 · Blocco 3: API dei report (generazione, elenco, dettaglio, download sicuro, nuovo rendering, permessi, audit)."""

from __future__ import annotations

import datetime as dt
import hashlib
import io
import re
from pathlib import Path

import pytest
from django.db import connection
from pypdf import PdfReader
from test_m4_snapshot import lead, media, run, world  # noqa: F401

from assessments.models import Outcome
from core import roles
from core.models import AdminAuditEvent, KpiSettings, RoleCapabilityOverride
from domain import kpi, reports
from projects.models import Project
from reports.models import ReportFile, ReportSnapshot

pytestmark = pytest.mark.django_db
API = "/api/v1/reports"
D = dt.timedelta


def pdf_text(data: bytes) -> str:
    return re.sub(r"\s+", " ", "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages))


def body_portfolio(today, **extra):
    return {"kind": "portfolio", "as_of": today.isoformat(), "from": (today - D(days=90)).isoformat(), **extra}


def post(client, payload):
    return client.post(API, payload, format="json")


def media_files(media: Path) -> set[str]:
    return {str(p.relative_to(media)) for p in (media / "reports").rglob("*.pdf")} if (media / "reports").exists() else set()


def audit(action: str):
    return AdminAuditEvent.objects.filter(action=action).order_by("created_at", "id")


# ── Generazione ────────────────────────────────────────────────────────────


def test_post_portafoglio_crea_snapshot_pdf_e_audit(api_as, media, world, today):
    response = post(api_as(roles.LEAD_SOLUTION), body_portfolio(today))
    assert response.status_code == 201, response.content
    data = response.json()
    assert (data["kind"], data["status"], data["can_download"], data["historical"]) == ("portfolio", "READY", True, False)
    assert data["pages"] >= 10 and data["bytes"] > 10_000 and data["renderer"] == "reportlab" and len(data["file_sha256"]) == 64
    assert data["options"] == {"include_project_appendix": True} and data["project"] is None
    assert data["payload_intact"] is True and data["ready_file_intact"] is True and len(data["files"]) == 1
    snapshot = ReportSnapshot.objects.get(pk=data["id"])
    assert snapshot.payload_sha256 == data["payload_sha256"] and snapshot.generated_by_username == "u_lead_solution"
    stored = snapshot.files.get()
    assert stored.sha256 == data["file_sha256"] and reports.verify_report_file(stored) and len(media_files(media)) == 1
    assert [e.action for e in AdminAuditEvent.objects.filter(action__startswith="report.").order_by("created_at", "id")] == ["report.generated", "report.rendered"]
    rendered = audit("report.rendered").get()
    assert rendered.details["file_sha256"] == stored.sha256 and rendered.details["payload_sha256"] == snapshot.payload_sha256
    assert rendered.actor_username == "u_lead_solution" and rendered.details["report_file"] == str(stored.pk)


@pytest.mark.parametrize(
    "extra, applied",
    [
        ({}, {}),
        ({"office": "OFFICE2"}, {"offices": ["OFFICE2"]}),
        ({"scope": ["ADERENZA", "DOCUMENTALE"], "priority": ["BLOCCANTE"]}, {"scopes": ["ADERENZA", "DOCUMENTALE"], "priorities": ["BLOCCANTE"]}),
        ({"status": ["ATTIVO", "SOSPESO"]}, {"statuses": ["ATTIVO", "SOSPESO"]}),
    ],
)
def test_il_portafoglio_usa_gli_stessi_filtri_e_valori_del_cruscotto(api_as, media, world, today, extra, applied):
    client = api_as(roles.MONITORAGGIO)
    office = str(world["office2"].pk)
    extra = {k: (office if v == "OFFICE2" else v) for k, v in extra.items()}
    applied = {k: ([office] if v == ["OFFICE2"] else v) for k, v in applied.items()}
    report = post(client, body_portfolio(today, include_project_appendix=False, **extra)).json()
    csv = {k: ",".join(v) if isinstance(v, list) else v for k, v in extra.items()}
    dashboard = client.get("/api/v1/kpi/dashboard", {"as_of": today.isoformat(), "from": (today - D(days=90)).isoformat(), **csv}).json()
    options, shown = dashboard.pop("options"), dashboard.pop("applied")
    snapshot = ReportSnapshot.objects.get(pk=report["id"])
    assert snapshot.payload["dashboard"] == dashboard and options  # stessi numeri della dashboard
    assert snapshot.filters == snapshot.payload["meta"]["filters"] == shown
    assert {k: shown[k] for k in applied} == applied
    assert report["preset"] == "custom" and report["status"] == "READY"


def test_preset_e_periodo_come_nel_cruscotto(api_as, media, world, today):
    client = api_as(roles.LEAD_SOLUTION)
    thirty = post(client, {"kind": "portfolio", "preset": "30", "include_project_appendix": False}).json()
    snap = ReportSnapshot.objects.get(pk=thirty["id"])
    assert (snap.as_of, snap.date_from, snap.filters["preset"]) == (today, today - D(days=30), "30")
    historical = post(client, {"kind": "portfolio", "as_of": (today - D(days=40)).isoformat(), "preset": "90", "include_project_appendix": False}).json()
    assert historical["historical"] is True and historical["as_of"] == (today - D(days=40)).isoformat()
    default = post(client, {"kind": "portfolio", "include_project_appendix": False}).json()
    assert (default["preset"], default["date_from"]) == ("365", (today - D(days=365)).isoformat())


def test_appendice_a_vera_o_falsa(api_as, media, world, today):
    client = api_as(roles.LEAD_SOLUTION)
    with_a = post(client, body_portfolio(today)).json()
    without = post(client, body_portfolio(today, include_project_appendix=False)).json()
    explicit = post(client, body_portfolio(today, include_project_appendix=True)).json()
    assert with_a["options"] == explicit["options"] == {"include_project_appendix": True}
    assert without["options"] == {"include_project_appendix": False}
    assert with_a["pages"] - without["pages"] == 3  # una scheda per progetto nel perimetro
    assert ReportSnapshot.objects.get(pk=without["id"]).payload["projects"] == []


def test_post_scheda_progetto(api_as, media, world, today):
    project = world["alfa"]
    response = post(api_as(roles.SOLUTION_ARCHITECT), {"kind": "project", "project_id": str(project.pk), "as_of": today.isoformat()})
    assert response.status_code == 201, response.content
    data = response.json()
    assert (data["kind"], data["status"]) == ("project", "READY")
    assert data["project"] == {"id": str(project.pk), "code": "SOL-2026-001", "name": "Alfa"} and data["title"].startswith("Scheda SOL-2026-001 Alfa al ")
    snapshot = ReportSnapshot.objects.get(pk=data["id"])
    assert (snapshot.kind, snapshot.project_id) == ("PROJECT", project.pk) and snapshot.payload["project"]["code"] == "SOL-2026-001"
    text = pdf_text(reports.read_verified(snapshot.files.get()))
    assert "SOL-2026-001 · Alfa" in text and "S3 · BOZZA" in text
    assert audit("report.generated").get().details["project"] == "SOL-2026-001"


@pytest.mark.parametrize("role", sorted(roles.ALL_ROLES))
def test_tutti_i_ruoli_ammessi_generano_e_scaricano(api_as, media, world, today, role):
    client = api_as(role)
    created = post(client, body_portfolio(today, include_project_appendix=False))
    assert created.status_code == 201 and created.json()["status"] == "READY"
    report_id = created.json()["id"]
    assert client.get(API).status_code == 200 and client.get(f"{API}/{report_id}").status_code == 200
    assert client.get(f"{API}/{report_id}/download").status_code == 200
    assert client.post(f"{API}/{report_id}/render").status_code == 201


@pytest.mark.parametrize(
    "payload, field",
    [
        ({}, "kind"),
        ({"kind": "altro"}, "kind"),
        ({"kind": "project"}, "project_id"),
        ({"kind": "project", "project_id": "00000000-0000-0000-0000-000000000000"}, "project_id"),
        ({"kind": "project", "project_id": "non-un-uuid"}, "project_id"),
        ({"kind": "portfolio", "office": ["non-un-uuid"]}, "office"),
        ({"kind": "portfolio", "status": ["INESISTENTE"]}, "status"),
        ({"kind": "portfolio", "scope": ["X"]}, "scope"),
        ({"kind": "portfolio", "preset": "7"}, "preset"),
        ({"kind": "portfolio", "as_of": "ieri"}, "as_of"),
        ({"kind": "portfolio", "preset": "custom"}, "from"),
        ({"kind": "portfolio", "include_project_appendix": "forse"}, "include_project_appendix"),
    ],
)
def test_validazioni_nessuno_snapshot_se_la_richiesta_e_invalida(api_as, media, world, payload, field):
    response = post(api_as(roles.LEAD_SOLUTION), payload)
    assert response.status_code == 400, response.content
    assert any(e["campo"].split(".")[0] == field for e in response.json()["errors"])
    assert ReportSnapshot.objects.count() == 0 and not media_files(media)


def test_as_of_futuro_e_periodo_invertito(api_as, media, world, today):
    client = api_as(roles.LEAD_SOLUTION)
    future = post(client, {"kind": "portfolio", "as_of": (today + D(days=1)).isoformat()})
    assert future.status_code == 400 and future.json()["code"] == "regola-r1"
    inverted = post(client, {"kind": "portfolio", "preset": "custom", "from": (today + D(days=2)).isoformat()})
    assert inverted.status_code == 400 and ReportSnapshot.objects.count() == 0


# ── Permessi ───────────────────────────────────────────────────────────────


def test_anonimo_401_e_senza_capability_403(api, api_as, media, world, today, make_user):
    ready = api_as(roles.LEAD_SOLUTION)
    created = post(ready, body_portfolio(today, include_project_appendix=False)).json()["id"]
    calls = [
        lambda c: c.get(API), lambda c: c.get(f"{API}/{created}"), lambda c: c.get(f"{API}/{created}/download"),
        lambda c: c.post(f"{API}/{created}/render"), lambda c: post(c, body_portfolio(today)),
    ]  # fmt: skip
    for call in calls:
        assert call(api).status_code == 401
    RoleCapabilityOverride.objects.create(role=roles.SOLUTION_ARCHITECT, capability="reports.generate", enabled=False)
    for client in (api_as(roles.SOLUTION_ARCHITECT), _login(make_user("senza_ruolo", None))):
        assert all(call(client).status_code == 403 for call in calls)
    assert ReportSnapshot.objects.count() == 1


def _login(user):
    from rest_framework.test import APIClient

    client = APIClient()
    client.force_login(user)
    return client


# ── Elenco e dettaglio ─────────────────────────────────────────────────────


@pytest.fixture
def catalog(world, media, today, users, lead):
    """Sei report: portafoglio e scheda, di utenti e date diverse; alcuni READY, uno FAILED, uno senza file."""
    alfa, beta = world["alfa"], world["beta"]
    made = []
    for kind, project, user, days_ago in (
        [("portfolio", None, lead, 5), ("portfolio", None, users[roles.MONITORAGGIO], 4), ("project", alfa, lead, 3), ("project", beta, users[roles.SOLUTION_ARCHITECT], 2), ("project", alfa, lead, 1), ("portfolio", None, lead, 0)]
    ):
        now = dt.datetime.now(dt.UTC) - D(days=days_ago)
        if kind == "portfolio":
            snap = reports.create_portfolio_snapshot(as_of=today - D(days=days_ago), include_project_appendix=False, user=user, now=now)
        else:
            snap = reports.create_project_snapshot(project, as_of=today - D(days=days_ago), user=user, now=now)
        made.append(snap)
    reports.store_report_file(made[0], b"%PDF-1.4 a", pages=3, renderer="reportlab", renderer_version="t")
    reports.store_report_file(made[1], b"%PDF-1.4 b", pages=4, renderer="reportlab", renderer_version="t")
    reports.store_report_failure(made[2], "boom", renderer="reportlab", renderer_version="t")
    reports.store_report_file(made[3], b"%PDF-1.4 d", pages=5, renderer="reportlab", renderer_version="t")
    reports.store_report_failure(made[4], "boom2", renderer="reportlab", renderer_version="t")
    reports.store_report_file(made[4], b"%PDF-1.4 e", pages=6, renderer="reportlab", renderer_version="t")  # FAILED poi READY
    return made  # made[5] senza file


def test_elenco_ordinamento_paginazione_e_metadata(api_as, catalog, world):
    client = api_as(roles.MONITORAGGIO)
    first = client.get(API, {"page_size": 4}).json()
    assert len(first["results"]) == 4 and first["next"]
    ids = [r["id"] for r in first["results"]]
    assert ids == [str(s.pk) for s in reversed(catalog)][:4]  # piu' recente per primo
    rest = client.get(first["next"]).json()
    assert [r["id"] for r in rest["results"]] == [str(s.pk) for s in reversed(catalog)][4:] and rest["next"] is None
    item = first["results"][0]  # l'ultimo creato: nessun file
    assert (item["status"], item["can_download"], item["latest_file"], item["file_sha256"], item["pages"]) == ("NONE", False, None, None, None)
    assert "payload" not in item and "filters" not in item  # l'elenco non porta il payload
    ready = next(r for r in first["results"] if r["id"] == str(catalog[4].pk))
    assert ready["status"] == "READY" and ready["files_count"] == 2 and ready["pages"] == 6 and ready["latest_file"]["status"] == "READY"
    assert ready["file_sha256"] == hashlib.sha256(b"%PDF-1.4 e").hexdigest() and ready["bytes"] == len(b"%PDF-1.4 e")
    assert ready["project"]["code"] == "SOL-2026-001" and ready["project"]["name"] == "Alfa" and ready["title"].startswith("Scheda SOL-2026-001 Alfa")
    assert {"id", "kind", "title", "as_of", "date_from", "generated_at", "generated_by", "renderer", "renderer_version", "payload_sha256", "schema_version", "historical"} <= set(ready)
    assert ready["generated_by"]["username"] == "u_lead_solution"


def test_elenco_filtri(api_as, catalog, world, users, today):
    client = api_as(roles.LEAD_SOLUTION)
    ids = lambda **q: {r["id"] for r in client.get(API, q).json()["results"]}  # noqa: E731
    sid = lambda *idx: {str(catalog[i].pk) for i in idx}  # noqa: E731
    assert ids(kind="portfolio") == sid(0, 1, 5) and ids(kind="PROJECT") == sid(2, 3, 4) and ids(kind="boh") == set()
    assert ids(status="READY") == sid(0, 1, 3, 4) and ids(status="NONE") == sid(5)
    assert ids(status="FAILED") == sid(2)  # lo stato e' quello dell'ultimo rendering (la 4 e' tornata READY)
    assert ids(project=str(world["alfa"].pk)) == sid(2, 4) and ids(project=str(world["beta"].pk)) == sid(3)
    assert ids(generated_by=users[roles.MONITORAGGIO].pk) == sid(1)
    assert ids(as_of_from=(today - D(days=2)).isoformat()) == sid(3, 4, 5)
    assert ids(as_of_to=(today - D(days=4)).isoformat()) == sid(0, 1)
    assert ids(generated_from=(today - D(days=1)).isoformat()) == sid(4, 5) and ids(generated_to=(today - D(days=4)).isoformat()) == sid(0, 1)
    assert ids(kind="project", status="READY", project=str(world["alfa"].pk)) == sid(4)


def test_elenco_senza_n_piu_uno(api_as, catalog, django_assert_max_num_queries):
    client = api_as(roles.LEAD_SOLUTION)
    with django_assert_max_num_queries(9):  # sessione, capability, conteggio pagina + prefetch: indipendente dal numero di report
        assert len(client.get(API, {"page_size": 6}).json()["results"]) == 6


def test_dettaglio(api_as, catalog):
    client = api_as(roles.MONITORAGGIO)
    detail = client.get(f"{API}/{catalog[4].pk}").json()
    assert [f["status"] for f in detail["files"]] == ["READY", "FAILED"] and detail["files"][1]["error"] == "boom2"  # dal piu' recente
    assert detail["payload_intact"] is True and detail["kpi_params"]["weight_blocking"] == 2 and detail["catalog_versions"][0]["code"] == "2026.1"
    assert detail["filters"]["preset"] == "custom" and detail["ready_file_intact"] is True
    assert client.get(f"{API}/{catalog[5].pk}").json()["status"] == "NONE"
    assert client.get(f"{API}/00000000-0000-0000-0000-000000000000").status_code == 404
    assert client.get(f"{API}/non-un-uuid").status_code == 404


# ── Download sicuro ────────────────────────────────────────────────────────


def test_download_headers_contenuto_e_audit(api_as, media, world, today):
    client = api_as(roles.LEAD_SOLUTION)
    report = post(client, body_portfolio(today, include_project_appendix=False)).json()
    response = client.get(f"{API}/{report['id']}/download")
    assert response.status_code == 200 and response["Content-Type"] == "application/pdf"
    data = response.content
    assert data.startswith(b"%PDF") and int(response["Content-Length"]) == len(data) == report["bytes"]
    assert hashlib.sha256(data).hexdigest() == report["file_sha256"]
    assert response["Content-Disposition"] == f'attachment; filename="Portfolio_ControlliSolution_{today.isoformat()}.pdf"'
    assert response["X-Content-Type-Options"] == "nosniff" and "no-store" in response["Cache-Control"]
    event = audit("report.downloaded").get()
    assert event.actor_username == "u_lead_solution" and event.target_id == report["id"]
    assert event.details["file_sha256"] == report["file_sha256"] and event.details["kind"] == "PORTFOLIO" and event.details["report_file"] == report["ready_file"]["id"]
    client.get(f"{API}/{report['id']}/download")
    assert audit("report.downloaded").count() == 2


def test_nome_file_sicuro_dai_dati_del_progetto(api_as, media, world, today):
    Project.objects.filter(pk=world["alfa"].pk).update(name='Prog/etto ../ "x"; è ü\r\nInjected: 1')
    client = api_as(roles.LEAD_SOLUTION)
    report = post(client, {"kind": "project", "project_id": str(world["alfa"].pk)}).json()
    disposition = client.get(f"{API}/{report['id']}/download")["Content-Disposition"]
    assert re.fullmatch(r'attachment; filename="SOL-2026-001_[A-Za-z0-9]{1,40}_\d{4}-\d{2}-\d{2}\.pdf"', disposition), disposition


def test_download_file_alterato_o_mancante_e_rifiutato(api_as, media, world, today):
    client = api_as(roles.LEAD_SOLUTION)
    report = post(client, body_portfolio(today, include_project_appendix=False)).json()
    stored = ReportFile.objects.get(pk=report["ready_file"]["id"])
    path = Path(stored.file.path)
    original = path.read_bytes()
    path.write_bytes(original + b"\n% manomesso")  # alterato (anche solo in coda)
    tampered = client.get(f"{API}/{report['id']}/download")
    assert tampered.status_code == 409 and tampered.json()["code"] == "report-file-alterato" and not tampered.content.startswith(b"%PDF")
    assert client.get(f"{API}/{report['id']}").json()["ready_file_intact"] is False
    path.write_bytes(original[:-5] + b"XXXXX")  # stessa dimensione, contenuto diverso
    assert client.get(f"{API}/{report['id']}/download").json()["code"] == "report-file-alterato"
    path.unlink()
    missing = client.get(f"{API}/{report['id']}/download")
    assert missing.status_code == 409 and missing.json()["code"] == "report-file-mancante" and str(media) not in missing.content.decode()
    assert audit("report.downloaded").count() == 0 and audit("report.integrity_failed").count() == 3
    path.write_bytes(original)  # ripristinato: torna scaricabile
    assert client.get(f"{API}/{report['id']}/download").status_code == 200


def test_download_senza_pdf_o_con_file_specifico(api_as, catalog):
    client = api_as(roles.LEAD_SOLUTION)
    assert client.get(f"{API}/{catalog[5].pk}/download").json()["code"] == "report-non-pronto"  # nessun file
    failed_only = client.get(f"{API}/{catalog[2].pk}/download")
    assert failed_only.status_code == 409 and failed_only.json()["code"] == "report-non-pronto"
    failed_id = str(catalog[4].files.get(status="FAILED").pk)
    assert client.get(f"{API}/{catalog[4].pk}/download", {"file": failed_id}).json()["code"] == "report-non-pronto"
    assert client.get(f"{API}/{catalog[4].pk}/download", {"file": "00000000-0000-0000-0000-000000000000"}).status_code == 400


# ── Nuovo rendering e fallimenti ───────────────────────────────────────────


def test_nuovo_rendering_usa_lo_snapshot_congelato(api_as, media, world, today, monkeypatch):
    client = api_as(roles.LEAD_SOLUTION)
    project = world["alfa"]
    report = post(client, {"kind": "project", "project_id": str(project.pk), "as_of": today.isoformat()}).json()
    before = ReportSnapshot.objects.filter(pk=report["id"]).values().get()
    first = ReportFile.objects.get(pk=report["ready_file"]["id"])
    first_text = pdf_text(reports.read_verified(first))
    # i dati applicativi cambiano dopo lo snapshot: parametri KPI, anagrafica, nuova sessione, Board
    row = KpiSettings.get_solo()
    row.weight_blocking = 5
    row.save()
    Project.objects.filter(pk=project.pk).update(name="Alfa RINOMINATO")
    run(world["beta"], 2, {"PRE-04": Outcome.NON_CONFORME, "AA-02": Outcome.NON_CONFORME}, executed=today, today=today)

    def forbidden(*a, **k):
        raise AssertionError("il nuovo rendering non deve ricalcolare né rileggere dati applicativi")

    for name in ("compute_dashboard", "load_portfolio", "load_board", "view_at"):
        monkeypatch.setattr(kpi, name, forbidden)
    again = client.post(f"{API}/{report['id']}/render")
    assert again.status_code == 201 and again.json()["status"] == "READY" and again.json()["files_count"] == 2
    assert ReportSnapshot.objects.filter(pk=report["id"]).values().get() == before  # snapshot intatto
    new = ReportFile.objects.exclude(pk=first.pk).get(snapshot_id=report["id"])
    assert new.pk != first.pk and new.file.name != first.file.name and reports.verify_report_file(first) and reports.verify_report_file(new)
    text = pdf_text(reports.read_verified(new))
    assert text == first_text and "Alfa RINOMINATO" not in text and "SOL-2026-001 · Alfa" in text  # contenuto congelato
    event = audit("report.rendered_again").get()
    assert event.details["report_file"] == str(new.pk) and event.details["file_sha256"] == new.sha256
    assert client.get(f"{API}/{report['id']}/download", {"file": str(first.pk)}).status_code == 200  # il PDF originale resta scaricabile


def test_fallimento_del_rendering_conserva_lo_snapshot_e_permette_il_retry(api_as, media, world, today, monkeypatch):
    client = api_as(roles.LEAD_SOLUTION)

    def boom(snapshot):
        raise RuntimeError(f"font mancante in {media}/reports/x.ttf e /srv/app/segreto/file.py")

    monkeypatch.setattr("domain.reports.renderer.render", boom)
    created = post(client, body_portfolio(today, include_project_appendix=False))
    assert created.status_code == 201
    data = created.json()
    assert (data["status"], data["can_download"], data["ready_file"], data["pages"]) == ("FAILED", False, None, None)
    assert data["latest_file"]["error"].startswith("RuntimeError: font mancante") and str(media) not in data["latest_file"]["error"] and "/srv/app" not in data["latest_file"]["error"]
    assert ReportSnapshot.objects.filter(pk=data["id"]).exists() and not media_files(media)  # snapshot salvo, nessun file orfano
    failed = audit("report.failed").get()
    assert failed.details["payload_sha256"] == data["payload_sha256"] and failed.details["report_file"] == data["latest_file"]["id"] and failed.actor_username == "u_lead_solution"
    assert client.get(f"{API}/{data['id']}/download").json()["code"] == "report-non-pronto"
    frozen = ReportSnapshot.objects.filter(pk=data["id"]).values().get()
    # il retry fallisce ancora: nuovo FAILED, nessun PDF
    again = client.post(f"{API}/{data['id']}/render").json()
    assert again["status"] == "FAILED" and again["files_count"] == 2 and audit("report.failed").count() == 2
    monkeypatch.undo()
    ok = client.post(f"{API}/{data['id']}/render").json()  # retry dopo FAILED: stesso snapshot, nuovo file
    assert (ok["status"], ok["files_count"], ok["payload_sha256"]) == ("READY", 3, data["payload_sha256"])
    assert [f["status"] for f in ok["files"]] == ["READY", "FAILED", "FAILED"] and audit("report.rendered").count() == 0 and audit("report.rendered_again").count() == 1
    assert ReportSnapshot.objects.filter(pk=data["id"]).values().get() == frozen
    # un nuovo rendering fallito non toglie il PDF READY precedente
    monkeypatch.setattr("domain.reports.renderer.render", boom)
    last = client.post(f"{API}/{data['id']}/render").json()
    assert last["status"] == "FAILED" and last["ready_file"]["id"] == ok["ready_file"]["id"] and last["can_download"] is True
    assert client.get(f"{API}/{data['id']}/download").status_code == 200


def test_scrittura_fallita_non_lascia_file_orfani(media, world, today, monkeypatch):
    snapshot = reports.create_portfolio_snapshot(as_of=today, include_project_appendix=False)

    def refuse(self, *a, **k):
        raise RuntimeError("database non raggiungibile")

    monkeypatch.setattr(ReportFile, "save", refuse)
    with pytest.raises(RuntimeError):
        reports.store_report_file(snapshot, b"%PDF-1.4 x", pages=1, renderer="r", renderer_version="1")
    assert not media_files(media) and snapshot.files.count() == 0


def test_snapshot_alterato_non_viene_renderizzato(api_as, media, world, today):
    client = api_as(roles.LEAD_SOLUTION)
    report = post(client, body_portfolio(today, include_project_appendix=False)).json()
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
        cursor.execute("ALTER TABLE reports_reportsnapshot DISABLE TRIGGER reports_reportsnapshot_immutable")
        cursor.execute("UPDATE reports_reportsnapshot SET payload = jsonb_set(payload, '{dashboard,cards,iaa_banca,value}', '\"1.00\"') WHERE id = %s", [report["id"]])
        response = client.post(f"{API}/{report['id']}/render")
        cursor.execute("ALTER TABLE reports_reportsnapshot ENABLE TRIGGER reports_reportsnapshot_immutable")
    assert response.status_code == 409 and response.json()["code"] == "report-integrita"
    assert ReportFile.objects.filter(snapshot_id=report["id"]).count() == 1  # nessun nuovo file
    assert audit("report.integrity_failed").get().details["phase"] == "render"
    assert client.get(f"{API}/{report['id']}").json()["payload_intact"] is False
