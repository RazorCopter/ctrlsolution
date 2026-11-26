"""`manage.py restore`: ripristina un backup prodotto da `manage.py backup`, già decifrato.

M5 B2. Richiede esplicitamente `--confirm` (operazione distruttiva: sovrascrive il database e
`MEDIA_ROOT` correnti). La decifratura e la verifica del manifest cifrato avvengono a monte, nello
script host `deploy/scripts/restore.sh`: questo comando lavora già sui file in chiaro di un
singolo `backup_id` e verifica comunque gli SHA-256 del manifest prima di toccare qualunque dato,
per non fidarsi ciecamente di un file arrivato da fuori.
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


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class Command(BaseCommand):
    help = "Ripristina un backup (manifest.json + db.sql.gz + media.tar.gz) già decifrato."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("backup_dir", type=Path, help="Cartella con manifest.json, db.sql.gz, media.tar.gz.")
        parser.add_argument("--confirm", action="store_true", help="Obbligatorio: operazione distruttiva.")

    def handle(self, *args: Any, **options: Any) -> None:
        if not options["confirm"]:
            raise CommandError("Specificare --confirm: il ripristino sovrascrive dati esistenti.")

        backup_dir: Path = options["backup_dir"]
        manifest_path = backup_dir / "manifest.json"
        if not manifest_path.is_file():
            raise CommandError(f"manifest.json non trovato in {backup_dir}")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

        db_path = backup_dir / manifest["db_filename"]
        media_path = backup_dir / manifest["media_filename"]
        for path, key in ((db_path, "db_sha256"), (media_path, "media_sha256")):
            if not path.is_file():
                raise CommandError(f"File di backup mancante: {path}")
            actual = _sha256(path)
            if actual != manifest[key]:
                raise CommandError(
                    f"SHA-256 non corrispondente per {path.name}: il backup potrebbe essere "
                    "corrotto o manomesso. Ripristino interrotto."
                )
        self.stdout.write(self.style.SUCCESS(f"Manifest {manifest['backup_id']} verificato (SHA-256 ok)."))

        db = settings.DATABASES["default"]
        env = {**os.environ, "PGPASSWORD": str(db["PASSWORD"])}
        self.stdout.write(f"Ripristino database da {db_path}...")
        import gzip

        sql_bytes = gzip.decompress(db_path.read_bytes())
        sql_text = sql_bytes.decode("utf-8")
        sql_text = "\n".join(
            line for line in sql_text.splitlines() if not line.startswith("SET transaction_timeout")
        )
        # Il database di destinazione deve essere vuoto/dedicato: il comando non fa DROP/CREATE,
        # lo decide l'orchestratore (restore.sh), che ricrea il DB prima di chiamare questo comando.
        proc = subprocess.run(
            [
                "psql",
                "-h", str(db["HOST"]), "-p", str(db["PORT"]), "-U", str(db["USER"]), "-d", str(db["NAME"]),
                "-v", "ON_ERROR_STOP=1",
            ],
            input=sql_text.encode("utf-8"),
            env=env,
            check=False,
        )
        if proc.returncode != 0:
            raise CommandError(f"Ripristino del database fallito (exit code {proc.returncode}).")

        media_root = Path(settings.MEDIA_ROOT)
        self.stdout.write(f"Ripristino media da {media_path} in {media_root}...")
        media_root.mkdir(parents=True, exist_ok=True)
        with tarfile.open(media_path, "r:gz") as tar:
            # L'archivio è stato creato con arcname="." (vedi backup.py): si estrae direttamente
            # dentro MEDIA_ROOT. filter="data" (Python 3.12+) rifiuta path assoluti e traversal
            # fuori dalla destinazione.
            tar.extractall(media_root, filter="data")

        self.stdout.write(self.style.SUCCESS(f"Ripristino di {manifest['backup_id']} completato."))
