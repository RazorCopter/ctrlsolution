"""`manage.py backup`: dump di PostgreSQL + MEDIA_ROOT, con manifest e SHA-256.

M5 B2. Produce file **in chiaro** (`--output-dir`, tipicamente una cartella temporanea dentro il
container backend): la cifratura e la retention (14 giornalieri + 3 mensili) sono responsabilità
dell'orchestratore a livello host (`deploy/scripts/backup.sh`), non di questo comando — qui si
genera solo un dump coerente e verificabile. Il comando NON decide dove va il risultato cifrato
né quanto si conserva: fa un lavoro, lo fa bene, e si ferma.

Non ferma PostgreSQL (decisione B2 §25): esegue `pg_dump` mentre il DB resta attivo. In produzione
il wrapper host può opzionalmente metter in pausa i servizi applicativi (backend/frontend) per una
finestra breve prima di invocare questo comando, per una maggiore coerenza percepita; il dump
stesso resta comunque internamente consistente (una singola transazione lato `pg_dump`).
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tarfile
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

SCRIPT_VERSION = "1"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class Command(BaseCommand):
    help = "Backup di PostgreSQL (pg_dump) e di MEDIA_ROOT, con manifest.json e SHA-256."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--output-dir",
            default=None,
            help="Cartella di destinazione per i file in chiaro (default: BACKUP_DIR o ./backups).",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        out_root = Path(options["output_dir"] or os.environ.get("BACKUP_DIR", "backups"))
        now = timezone.localtime()
        backup_id = now.strftime("%Y%m%d-%H%M%S")
        out_dir = out_root / backup_id
        out_dir.mkdir(parents=True, exist_ok=True)

        db = settings.DATABASES["default"]
        db_path = out_dir / "db.sql.gz"
        self.stdout.write(f"pg_dump -> {db_path}")
        env = {**os.environ, "PGPASSWORD": str(db["PASSWORD"])}
        pg_dump = subprocess.Popen(
            [
                "pg_dump",
                "-h", str(db["HOST"]), "-p", str(db["PORT"]), "-U", str(db["USER"]), "-d", str(db["NAME"]),
                "--no-owner", "--no-comments",
            ],
            stdout=subprocess.PIPE,
            env=env,
        )
        with db_path.open("wb") as handle:
            gzip_proc = subprocess.Popen(["gzip", "-9"], stdin=pg_dump.stdout, stdout=handle)
            if pg_dump.stdout:
                pg_dump.stdout.close()
            gzip_proc.communicate()
            pg_rc, gzip_rc = pg_dump.wait(), gzip_proc.returncode
        if pg_rc != 0 or gzip_rc != 0:
            raise CommandError(f"pg_dump/gzip non riusciti (pg_dump={pg_rc}, gzip={gzip_rc}).")

        media_root = Path(settings.MEDIA_ROOT)
        media_path = out_dir / "media.tar.gz"
        self.stdout.write(f"media ({media_root}) -> {media_path}")
        with tarfile.open(media_path, "w:gz") as tar:
            if media_root.is_dir():
                # arcname="." (non il nome di MEDIA_ROOT): il restore estrae così direttamente
                # dentro MEDIA_ROOT, indipendentemente da come si chiama la cartella configurata.
                tar.add(media_root, arcname=".")
            else:
                # MEDIA_ROOT non ancora creato (nessun file caricato): archivio vuoto ma valido,
                # non un errore — il backup deve restare possibile anche a freddo.
                tar.add(os.devnull, arcname="./.vuoto")

        manifest = {
            "backup_id": backup_id,
            "created_at": now.isoformat(),
            "release_commit": os.environ.get("RELEASE_COMMIT", "unknown"),
            "db_filename": db_path.name,
            "media_filename": media_path.name,
            "db_sha256": _sha256(db_path),
            "media_sha256": _sha256(media_path),
            "db_bytes": db_path.stat().st_size,
            "media_bytes": media_path.stat().st_size,
            "script_version": SCRIPT_VERSION,
        }
        manifest_path = out_dir / "manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

        self.stdout.write(self.style.SUCCESS(f"Backup {backup_id} completato in {out_dir}"))
        self.stdout.write(json.dumps(manifest, ensure_ascii=False))
