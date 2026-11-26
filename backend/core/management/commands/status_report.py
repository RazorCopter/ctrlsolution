"""`manage.py status_report`: riepilogo operativo non distruttivo (M5 B3).

Pensato per un operatore che vuole sapere "come sta il sistema adesso" senza aprire la shell
Django: versione/release, migrazioni pendenti, DB, MEDIA_ROOT, ultimo backup conosciuto, spazio
disco dove rilevabile senza privilegi aggiuntivi, stato applicativo (via `/health`, riusato come
funzione, non via HTTP), numero di report FAILED. Non modifica nulla.
"""

from __future__ import annotations

import json
import os
import shutil
from io import StringIO
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone


def _release() -> str:
    return os.environ.get("RELEASE_COMMIT", "unknown")


def _pending_migrations() -> list[str]:
    executor = MigrationExecutor(connection)
    plan = executor.migration_plan(executor.loader.graph.leaf_nodes())
    return [f"{m.app_label}.{m.name}" for m, _backwards in plan]


def _database_ok() -> tuple[bool, str]:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return True, "ok"
    except Exception as exc:  # pragma: no cover - solo diagnostica operatore
        return False, f"errore: {exc.__class__.__name__}"


def _media_root() -> dict[str, Any]:
    media_root = Path(settings.MEDIA_ROOT)
    info: dict[str, Any] = {"path_exists": media_root.is_dir()}
    try:
        usage = shutil.disk_usage(media_root if media_root.is_dir() else media_root.anchor or ".")
        info["disk_total_gb"] = round(usage.total / 1e9, 1)
        info["disk_used_gb"] = round(usage.used / 1e9, 1)
        info["disk_free_gb"] = round(usage.free / 1e9, 1)
        info["disk_free_pct"] = round(100 * usage.free / usage.total, 1) if usage.total else None
    except OSError:
        info["disk_total_gb"] = info["disk_used_gb"] = info["disk_free_gb"] = info["disk_free_pct"] = None
    return info


def _last_backup() -> dict[str, Any]:
    """Il container applicativo non vede di norma i backup cifrati (vivono sull'host, fuori dai
    volumi montati per disegno - M5 B2): qui si guarda solo `BACKUP_DIR` (lo scratch in chiaro
    usato da `manage.py backup`), utile quando il comando gira fuori da Docker o con quel volume
    montato apposta. Altrove si dichiara onestamente che non è verificabile da qui."""
    backup_dir = os.environ.get("BACKUP_DIR")
    if not backup_dir:
        return {"checked_from": "BACKUP_DIR non impostato in questo ambiente", "backup_id": None}
    root = Path(backup_dir)
    if not root.is_dir():
        return {"checked_from": str(root), "backup_id": None, "detail": "cartella non trovata"}
    runs = sorted((p for p in root.iterdir() if p.is_dir()), reverse=True)
    if not runs:
        return {"checked_from": str(root), "backup_id": None, "detail": "nessun backup trovato"}
    manifest_path = runs[0] / "manifest.json"
    if not manifest_path.is_file():
        return {"checked_from": str(root), "backup_id": runs[0].name, "detail": "manifest.json assente"}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    return {"checked_from": str(root), **manifest}


class Command(BaseCommand):
    help = "Riepilogo operativo non distruttivo: versione, migrazioni, DB, MEDIA_ROOT, backup, report FAILED."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--json", action="store_true", help="Output JSON invece che testo.")

    def handle(self, *args: Any, **options: Any) -> None:
        from reports.models import ReportFile

        db_ok, db_detail = _database_ok()
        pending = _pending_migrations()

        collectstatic_out = StringIO()
        try:
            call_command("collectstatic", "--dry-run", "--noinput", stdout=collectstatic_out, verbosity=0)
            static_ok = True
        except Exception:
            static_ok = False

        report = {
            "checked_at": timezone.now().isoformat(),
            "release_commit": _release(),
            "database": {"ok": db_ok, "detail": db_detail},
            "migrations": {"pending": pending, "up_to_date": not pending},
            "static_collectable": static_ok,
            "media_root": _media_root(),
            "last_backup": _last_backup(),
            "reports_failed_count": ReportFile.objects.filter(status=ReportFile.Status.FAILED).count(),
            "reports_total_count": ReportFile.objects.count(),
        }

        if options["json"]:
            self.stdout.write(json.dumps(report, indent=2, ensure_ascii=False))
            return

        self.stdout.write(f"Rilevazione: {report['checked_at']}")
        self.stdout.write(f"Release: {report['release_commit']}")
        self.stdout.write(f"Database: {'OK' if db_ok else 'ERRORE'} ({db_detail})")
        self.stdout.write(
            "Migrazioni: "
            + ("tutte applicate" if not pending else f"{len(pending)} pendenti ({', '.join(pending)})")
        )
        media = report["media_root"]
        self.stdout.write(
            f"MEDIA_ROOT: {'presente' if media['path_exists'] else 'ASSENTE'}"
            + (
                f" · spazio libero {media['disk_free_gb']} GB di {media['disk_total_gb']} GB ({media['disk_free_pct']}%)"
                if media.get("disk_total_gb") is not None
                else " · spazio disco non rilevabile"
            )
        )
        backup = report["last_backup"]
        if backup.get("backup_id"):
            self.stdout.write(
                f"Ultimo backup: {backup['backup_id']} ({backup.get('created_at', '?')}, "
                f"db {backup.get('db_bytes', '?')} byte, media {backup.get('media_bytes', '?')} byte)"
            )
        else:
            self.stdout.write(f"Ultimo backup: non verificabile da qui ({backup.get('checked_from')})")
        self.stdout.write(
            f"Report: {report['reports_total_count']} totali, {report['reports_failed_count']} FAILED"
        )
        if not db_ok or pending or not media["path_exists"]:
            self.stdout.write(self.style.WARNING("Attenzione: uno o più controlli segnalano un problema."))
        else:
            self.stdout.write(self.style.SUCCESS("Stato applicativo nominale."))
