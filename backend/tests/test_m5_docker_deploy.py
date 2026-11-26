"""M5 B2 · healthcheck estesa e comandi `backup`/`restore` (dump + manifest + SHA-256).

I test di backup/restore richiedono `pg_dump`/`psql` sul `PATH`: sul Windows di sviluppo di
questo progetto si trovano in `C:\\dev\\pg-download\\extract17\\pgsql\\bin` (stesso binario
usato da `pg_ctl` in `docs/STATO_SVILUPPO.md`); altrove si salta con un messaggio chiaro invece
di fallire la suite su una macchina senza client PostgreSQL.
"""

from __future__ import annotations

import gzip
import shutil
import subprocess
import tarfile
from pathlib import Path

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

pytestmark = pytest.mark.django_db
API = "/api/v1"

_WINDOWS_PG_BIN = Path(r"C:\dev\pg-download\extract17\pgsql\bin")


def _pg_dump_path() -> str | None:
    found = shutil.which("pg_dump")
    if found:
        return found
    candidate = _WINDOWS_PG_BIN / "pg_dump.exe"
    return str(candidate) if candidate.is_file() else None


requires_pg_client = pytest.mark.skipif(
    _pg_dump_path() is None, reason="pg_dump non trovato sul PATH né nel percorso di sviluppo noto"
)


@pytest.fixture
def pg_client_path(monkeypatch):
    """Garantisce `pg_dump`/`psql`/`gzip` sul PATH del processo di test."""
    if shutil.which("pg_dump") is None and _WINDOWS_PG_BIN.is_dir():
        monkeypatch.setenv("PATH", f"{_WINDOWS_PG_BIN};{__import__('os').environ.get('PATH', '')}")


# ── Healthcheck estesa (M5 B2 §17) ───────────────────────────────────────────


def test_health_ok_controlla_database_e_media_root(api, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    response = api.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["checks"] == {"database": "ok", "media_root": "ok"}


def test_health_degraded_se_media_root_non_scrivibile(api, settings, tmp_path, monkeypatch):
    """Simula MEDIA_ROOT non scrivibile senza dipendere da permessi POSIX (diversi su Windows):
    si forza l'eccezione nel controllo stesso."""
    settings.MEDIA_ROOT = tmp_path / "media"
    import core.views as views

    monkeypatch.setattr(
        views, "_check_media_root", lambda: (False, "errore"), raising=True
    )
    response = api.get("/health")
    assert response.status_code == 503
    assert response.json()["status"] == "degraded"
    assert response.json()["checks"]["media_root"] == "errore"


def test_health_non_espone_dettagli_interni(api, settings, tmp_path):
    """Nessun path assoluto né traceback nella risposta, anche in caso di errore (M5 B1 §F)."""
    settings.MEDIA_ROOT = tmp_path / "media"
    response = api.get("/health")
    body = str(response.content)
    assert str(tmp_path) not in body
    assert "Traceback" not in body


# ── backup / restore (M5 B2 §23-28): round-trip reale su PostgreSQL ─────────


@requires_pg_client
def test_backup_produce_manifest_coerente(pg_client_path, tmp_path, project):
    """`project` (fixture di conftest) garantisce almeno una riga reale nel DB di test."""
    out_dir = tmp_path / "backups"
    call_command("backup", f"--output-dir={out_dir}")

    runs = list(out_dir.iterdir())
    assert len(runs) == 1
    run_dir = runs[0]
    manifest = __import__("json").loads((run_dir / "manifest.json").read_text(encoding="utf-8"))

    assert manifest["backup_id"] == run_dir.name
    assert (run_dir / manifest["db_filename"]).is_file()
    assert (run_dir / manifest["media_filename"]).is_file()
    assert manifest["db_bytes"] > 0

    # Il dump gzip contiene davvero dei dati SQL (non è un file vuoto/corrotto).
    sql = gzip.decompress((run_dir / manifest["db_filename"]).read_bytes()).decode("utf-8")
    assert "CREATE TABLE" in sql or "COPY " in sql


@requires_pg_client
@pytest.mark.django_db(transaction=True)
def test_backup_poi_restore_round_trip_su_db_dedicato(pg_client_path, tmp_path, project, settings):
    """Backup dal DB di test di pytest, restore su un secondo database **dedicato e usa-e-getta**
    creato apposta per questo test (mai sul DB di test di pytest né, a maggior ragione, su quello
    di sviluppo): verifica che i dati tornino identici.

    `transaction=True` è necessario: di default pytest-django avvolge ogni test in una
    transazione mai confermata, invisibile a `pg_dump` (che apre una connessione separata) — senza
    questo marcatore il backup vedrebbe sempre zero righe."""
    from django.db import connection

    db = settings.DATABASES["default"]
    disposable = f"{db['NAME']}_m5_restore_test"
    env = {**__import__("os").environ, "PGPASSWORD": str(db["PASSWORD"])}

    # Il DB dedicato non può essere creato/droppato dentro una transazione psycopg aperta: si usa
    # una connessione psql separata, come farebbe l'orchestratore di restore reale.
    def _psql(dbname: str, sql: str) -> None:
        subprocess.run(
            ["psql", "-h", str(db["HOST"]), "-p", str(db["PORT"]), "-U", str(db["USER"]), "-d", dbname, "-c", sql],
            env=env,
            check=True,
            capture_output=True,
        )

    _psql("postgres", f'DROP DATABASE IF EXISTS "{disposable}";')
    _psql("postgres", f'CREATE DATABASE "{disposable}";')
    try:
        out_dir = tmp_path / "backups"
        call_command("backup", f"--output-dir={out_dir}")
        run_dir = next(out_dir.iterdir())

        restored_media = tmp_path / "restored-media"
        with __import__("django.test").test.override_settings(
            DATABASES={**settings.DATABASES, "default": {**db, "NAME": disposable}},
            MEDIA_ROOT=str(restored_media),
        ):
            # `restore` apre la propria connessione via psql (non l'ORM): l'override serve solo
            # a far leggere a `settings.DATABASES`/`MEDIA_ROOT` i valori giusti dal comando.
            call_command("restore", str(run_dir), "--confirm")

        result = subprocess.run(
            [
                "psql", "-h", str(db["HOST"]), "-p", str(db["PORT"]), "-U", str(db["USER"]), "-d", disposable,
                "-t", "-c", "SELECT count(*) FROM projects_project;",
            ],
            env=env,
            check=True,
            capture_output=True,
            text=True,
        )
        restored_count = int(result.stdout.strip())
        with connection.cursor() as cursor:
            cursor.execute("SELECT count(*) FROM projects_project")
            original_count = cursor.fetchone()[0]
        assert restored_count == original_count > 0
    finally:
        connection.close()
        _psql("postgres", f'DROP DATABASE IF EXISTS "{disposable}";')


@requires_pg_client
def test_restore_rifiuta_manifest_manomesso(pg_client_path, tmp_path, project):
    out_dir = tmp_path / "backups"
    call_command("backup", f"--output-dir={out_dir}")
    run_dir = next(out_dir.iterdir())

    # Altera un byte del dump: lo SHA-256 nel manifest non corrisponde più.
    db_dump = run_dir / "db.sql.gz"
    data = bytearray(db_dump.read_bytes())
    data[20] ^= 0xFF
    db_dump.write_bytes(bytes(data))

    with pytest.raises(CommandError, match="SHA-256 non corrispondente"):
        call_command("restore", str(run_dir), "--confirm")


def test_restore_richiede_confirm_esplicito(tmp_path):
    with pytest.raises(CommandError, match="--confirm"):
        call_command("restore", str(tmp_path))


def test_restore_fallisce_se_manifest_assente(tmp_path):
    with pytest.raises(CommandError, match=r"manifest\.json"):
        call_command("restore", str(tmp_path), "--confirm")


@requires_pg_client
def test_backup_include_media_root_non_solo_db(pg_client_path, tmp_path, project, settings):
    """IL-026: il backup deve comprendere MEDIA_ROOT, non solo il database."""
    media_root = tmp_path / "media"
    media_root.mkdir()
    (media_root / "evidenze").mkdir()
    (media_root / "evidenze" / "verbale.pdf").write_bytes(b"%PDF-contenuto-di-prova")
    settings.MEDIA_ROOT = str(media_root)

    out_dir = tmp_path / "backups"
    call_command("backup", f"--output-dir={out_dir}")
    run_dir = next(out_dir.iterdir())

    with tarfile.open(run_dir / "media.tar.gz", "r:gz") as tar:
        names = tar.getnames()
    assert any("verbale.pdf" in name for name in names)
