"""`manage.py import_controlli_xlsx <file> [--dry-run]`: import idempotente (Discovery §5.7)."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from importers.anomaly_report import write_anomaly_report
from importers.controlli_apply import ImportFutureAsOf, run_import


class Command(BaseCommand):
    help = "Importa ControlliSolution_2026.xlsx (progetti, sessioni, esiti) con anomalie IMP-xx."

    def add_arguments(self, parser) -> None:
        parser.add_argument("file", nargs="?", default=str(settings.CONTROLLI_XLSX))
        parser.add_argument("--dry-run", action="store_true", help="Simula: nessuna scrittura.")
        parser.add_argument(
            "--as-of",
            help="Data di riferimento YYYY-MM-DD (default oggi): date successive = PIANIFICATE.",
        )
        parser.add_argument("--user", help="Username che risulta autore dell'import.")
        parser.add_argument("--anomalies-xlsx", help="Scrive il report anomalie in questo .xlsx.")

    def handle(self, *args, **options) -> None:
        path = Path(options["file"])
        if not path.is_file():
            raise CommandError(f"File non trovato: {path}")
        as_of = dt.date.fromisoformat(options["as_of"]) if options["as_of"] else None
        user = None
        if options["user"]:
            user = get_user_model().objects.filter(username=options["user"]).first()
            if user is None:
                raise CommandError(f"Utente inesistente: {options['user']}")
        try:
            result = run_import(path, as_of=as_of, dry_run=options["dry_run"], user=user)
        except ImportFutureAsOf as exc:
            raise CommandError(str(exc)) from exc

        report = result.report
        mode = "SIMULAZIONE (nessuna scrittura)" if result.dry_run else "APPLICATO"
        self.stdout.write(self.style.SUCCESS(f"Import {mode} · as_of={result.as_of} · sha256={result.content_hash[:12]}…"))
        self.stdout.write(f"Progetti nel file: {report['projects']}")
        for key, value in sorted(report["counters"].items()):
            self.stdout.write(f"  {key}: {value}")
        self.stdout.write(f"Anomalie: {report['anomalies_total']} {report['anomalies_by_rule']}")
        if options["anomalies_xlsx"]:
            out = write_anomaly_report(result.anomalies, options["anomalies_xlsx"])
            self.stdout.write(f"Report anomalie: {out}")
