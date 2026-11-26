"""M5 B2.2 Blocco B · Database & Backup: stato, backup applicativo, verifica integrità, piano di
ripristino, reset controllato. Nessuna operazione distruttiva è mai raggiungibile da un endpoint
HTTP: `reset_test_environment` è testato solo via `call_command` (CLI), mai via API."""

from __future__ import annotations

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection

from core import roles
from core.models import AdminAuditEvent

pytestmark = pytest.mark.django_db
API = "/api/v1"


@pytest.fixture
def backup_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("BACKUP_DIR", str(tmp_path / "backups"))
    return tmp_path / "backups"


# ── 1. Permessi ──────────────────────────────────────────────────────────


@pytest.mark.parametrize("role", [roles.SOLUTION_ARCHITECT, roles.LEAD_SOLUTION, roles.MONITORAGGIO])
def test_system_status_negato_a_non_admin(api_as, role):
    assert api_as(role).get(f"{API}/system/status").status_code == 403


@pytest.mark.parametrize("role", [roles.SOLUTION_ARCHITECT, roles.LEAD_SOLUTION, roles.MONITORAGGIO])
def test_backup_negato_a_non_admin(api_as, role):
    client = api_as(role)
    assert client.get(f"{API}/system/backups").status_code == 403
    assert client.post(f"{API}/system/backups", {}, format="json").status_code == 403


def test_system_status_consentito_ad_admin(api_as, backup_dir):
    response = api_as(roles.ADMIN).get(f"{API}/system/status")
    assert response.status_code == 200
    body = response.json()
    assert body["database"]["ok"] is True
    assert "version" not in str(body).lower() or "password" not in str(body).lower()
    assert {"database", "media_root", "last_backup", "backups_count", "reports", "last_import_batch", "environment"} <= set(body)


def test_status_non_espone_segreti(api_as, backup_dir, settings):
    body = api_as(roles.ADMIN).get(f"{API}/system/status").json()
    dump = str(body)
    assert settings.SECRET_KEY not in dump
    assert connection.settings_dict.get("PASSWORD", "") not in dump or not connection.settings_dict.get("PASSWORD")


# ── 2-3. Backup manuale, differenza applicativo/cifrato ─────────────────────


def test_backup_manuale_crea_db_media_manifest(api_as, backup_dir, project):
    response = api_as(roles.ADMIN).post(f"{API}/system/backups", {}, format="json")
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "READY"
    assert body["db_present"] is True and body["media_present"] is True
    assert body["encrypted"] is False  # backup applicativo: mai cifrato qui, per disegno
    assert body["db_sha256"] and body["media_sha256"]
    assert AdminAuditEvent.objects.filter(action="backup.created", target_id=body["backup_id"]).exists()


def test_backup_senza_backup_dir_fallisce_in_modo_pulito(api_as, monkeypatch):
    monkeypatch.delenv("BACKUP_DIR", raising=False)
    response = api_as(roles.ADMIN).post(f"{API}/system/backups", {}, format="json")
    assert response.status_code == 502
    assert response.json()["status"] == "FAILED"
    assert AdminAuditEvent.objects.filter(action="backup.failed").exists()


def test_restore_plan_non_esegue_nulla_e_non_ha_segreti(api_as, backup_dir, settings):
    created = api_as(roles.ADMIN).post(f"{API}/system/backups", {}, format="json").json()
    response = api_as(roles.ADMIN).get(f"{API}/system/backups/{created['backup_id']}/restore-plan")
    assert response.status_code == 200
    body = response.json()
    assert "restore.sh" in body["operator_command"]
    assert "--confirm-restore" in body["operator_command"]
    assert settings.SECRET_KEY not in str(body)


# ── 4-5. Storico, verifica integrità, tampering ─────────────────────────────


def test_storico_backup_e_verifica_integrita(api_as, backup_dir):
    admin = api_as(roles.ADMIN)
    created = admin.post(f"{API}/system/backups", {}, format="json").json()
    history = admin.get(f"{API}/system/backups").json()
    assert any(b["backup_id"] == created["backup_id"] for b in history["results"])

    verify = admin.post(f"{API}/system/backups/{created['backup_id']}/verify", {}, format="json")
    assert verify.status_code == 200
    assert verify.json()["integrity"] == "INTEGRO"
    assert AdminAuditEvent.objects.filter(action="backup.verified", target_id=created["backup_id"]).exists()


def test_verifica_rileva_manomissione_senza_modificare_il_backup(api_as, backup_dir):
    admin = api_as(roles.ADMIN)
    created = admin.post(f"{API}/system/backups", {}, format="json").json()
    db_file = backup_dir / created["backup_id"] / "db.sql.gz"
    original = db_file.read_bytes()
    data = bytearray(original)
    data[10] ^= 0xFF
    db_file.write_bytes(bytes(data))

    verify = admin.post(f"{API}/system/backups/{created['backup_id']}/verify", {}, format="json")
    assert verify.json()["integrity"] == "NON_INTEGRO"
    # La verifica non ripara né altera ulteriormente il file manomesso.
    assert db_file.read_bytes() == bytes(data)


def test_verifica_backup_incompleto(api_as, backup_dir):
    admin = api_as(roles.ADMIN)
    created = admin.post(f"{API}/system/backups", {}, format="json").json()
    (backup_dir / created["backup_id"] / "media.tar.gz").unlink()

    verify = admin.post(f"{API}/system/backups/{created['backup_id']}/verify", {}, format="json")
    assert verify.json()["integrity"] == "INCOMPLETO"


def test_nessuna_api_esegue_un_restore(api_as, backup_dir):
    """Il perimetro esposto resta sola-lettura/azioni sicure: nessuna rotta accetta un comando
    di ripristino effettivo."""
    admin = api_as(roles.ADMIN)
    created = admin.post(f"{API}/system/backups", {}, format="json").json()
    # L'unica azione sul backup_id oltre a verify/restore-plan non esiste: un tentativo di
    # "restore" diretto non è una rotta valida.
    assert admin.post(f"{API}/system/backups/{created['backup_id']}/restore", {}, format="json").status_code == 404


# ── 8. Import rollback (riuso, non riscritto) ───────────────────────────────


def test_last_import_batch_info_riusa_rollback_blockers(api_as, backup_dir):
    from imports.models import ImportBatch

    batch = ImportBatch.objects.create(
        source_filename="test.xlsx", content_hash="x" * 64, status=ImportBatch.Status.APPLIED,
        as_of="2026-01-01", report={},
    )  # fmt: skip
    body = api_as(roles.ADMIN).get(f"{API}/system/status").json()
    assert body["last_import_batch"]["id"] == str(batch.pk)
    assert "can_rollback" in body["last_import_batch"]
    assert "rollback_blockers" in body["last_import_batch"]


# ── 9-10. Reset ambiente di test (solo CLI, mai via API) ────────────────────


def test_reset_rifiutato_senza_flag_ambiente(monkeypatch, backup_dir):
    monkeypatch.delenv("ALLOW_TEST_RESET", raising=False)
    with pytest.raises(CommandError, match="ALLOW_TEST_RESET"):
        call_command("reset_test_environment", "--confirm", connection.settings_dict["NAME"])


def test_reset_rifiutato_in_produzione_anche_con_flag(monkeypatch, backup_dir):
    """Non si simula con `settings.DEBUG = False`: il test runner di Django lo forza già a
    False per qualunque test, a prescindere dall'ambiente — qui si simula l'unico segnale che
    il comando controlla davvero: il settings module di produzione attivo."""
    monkeypatch.setenv("ALLOW_TEST_RESET", "true")
    monkeypatch.setenv("DJANGO_SETTINGS_MODULE", "config.settings.prod")
    with pytest.raises(CommandError, match="produzione"):
        call_command("reset_test_environment", "--confirm", connection.settings_dict["NAME"])


def test_reset_rifiutato_senza_conferma_nominativa_corretta(monkeypatch, backup_dir):
    monkeypatch.setenv("ALLOW_TEST_RESET", "true")
    with pytest.raises(CommandError, match="non corrispondente"):
        call_command("reset_test_environment", "--confirm", "nome-sbagliato")


def test_reset_backup_fallito_blocca_il_reset(monkeypatch):
    """Senza BACKUP_DIR il backup preventivo fallisce: il reset non deve procedere."""
    monkeypatch.setenv("ALLOW_TEST_RESET", "true")
    monkeypatch.delenv("BACKUP_DIR", raising=False)
    with pytest.raises(CommandError, match=r"[Bb]ackup preventivo"):
        call_command("reset_test_environment", "--confirm", connection.settings_dict["NAME"])


@pytest.mark.django_db(transaction=True)
def test_reset_esegue_backup_preventivo_elimina_dati_resettabili_e_bootstrap(
    monkeypatch, tmp_path, project, make_user
):
    """`transaction=True`: il reset usa `pg_dump` in un processo separato (come il backup reale,
    M5 B2), quindi i dati del progetto devono essere davvero committati, non in una transazione
    di test mai confermata."""
    monkeypatch.setenv("ALLOW_TEST_RESET", "true")
    monkeypatch.setenv("BACKUP_DIR", str(tmp_path / "backups"))
    db_name = connection.settings_dict["NAME"]

    from projects.models import Project

    assert Project.objects.filter(pk=project.pk).exists()

    out = __import__("io").StringIO()
    call_command("reset_test_environment", "--confirm", db_name, stdout=out)
    text = out.getvalue()

    assert not Project.objects.filter(pk=project.pk).exists()
    assert "Backup preventivo" in text and "INTEGRO" in text
    assert "Stato applicativo nominale" in text
    assert AdminAuditEvent.objects.filter(action="environment.reset", target_id=db_name).exists()

    # bootstrap_roles ha ricreato/confermato i gruppi: i ruoli restano utilizzabili.
    from django.contrib.auth.models import Group

    assert Group.objects.filter(name=roles.ADMIN).exists()


@pytest.mark.django_db(transaction=True)
def test_reset_non_elimina_progetto_con_report_e_lo_segnala(monkeypatch, tmp_path, project, today):
    """Perimetro esatto del reset (M4): un progetto con un report generato resta protetto da
    `ReportSnapshot.project` (PROTECT) — il reset lo salta e lo dichiara, non bypassa il trigger."""
    import datetime as dt

    from domain import reports as reports_domain

    monkeypatch.setenv("ALLOW_TEST_RESET", "true")
    monkeypatch.setenv("BACKUP_DIR", str(tmp_path / "backups"))

    snapshot = reports_domain.create_project_snapshot(
        project, as_of=today, date_from=today - dt.timedelta(days=90)
    )
    reports_domain.render_snapshot(snapshot)

    db_name = connection.settings_dict["NAME"]
    out = __import__("io").StringIO()
    call_command("reset_test_environment", "--confirm", db_name, stdout=out)
    text = out.getvalue()

    from projects.models import Project

    assert Project.objects.filter(pk=project.pk).exists()
    assert project.code in text and "report generato" in text.lower()


def test_reset_non_e_mai_raggiungibile_da_api(api_as, backup_dir):
    """Nessuna rotta HTTP, con nessun ruolo, può innescare il reset: non esiste nel routing."""
    admin = api_as(roles.ADMIN)
    for path in ("/system/reset", "/system/environment/reset", "/system/backups/reset"):
        assert admin.post(f"{API}{path}", {}, format="json").status_code == 404


def test_nessun_docker_socket_e_nessuna_chiave_privata_nel_backend(backup_dir):
    """Controllo architetturale: `domain/system_admin.py` non apre un socket Docker né richiama
    strumenti di cifratura (quelli restano nello script host, M5 B2). Il nome "docker" compare
    legittimamente in commenti/docstring (spiega dove avviene il restore reale): qui si cerca
    solo un uso effettivo, non la parola in prosa."""
    import domain.system_admin as module

    content = open(module.__file__, encoding="utf-8").read()
    for forbidden in ("docker.sock", "import docker", "paramiko", "subprocess", " gpg ", "age -"):
        assert forbidden not in content.lower()


def test_create_backup_non_invoca_strumenti_di_cifratura():
    """La cifratura resta nello script host (`deploy/scripts/backup.sh`, M5 B2): il dominio
    applicativo non deve chiamare age/gpg né alcun processo di cifratura."""
    import inspect

    from domain import system_admin as module

    source = inspect.getsource(module.create_backup)
    for forbidden in ("age ", "gpg", "encrypt"):
        assert forbidden not in source.lower()
