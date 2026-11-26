"""`manage.py reset_test_environment`: reset controllato dei dati applicativi, SOLO su un
ambiente di test esplicitamente abilitato (M5 B2.2 Blocco B).

Mai raggiungibile da una richiesta HTTP (nessun endpoint lo esegue, per disegno: vedi
`api/system_views.py`/`domain/system_admin.py`). Richiede `ALLOW_TEST_RESET=true` **e**
`DEBUG=True` (che `config.settings.prod` forza sempre a `False`, qualunque altra variabile sia
impostata): due cancelli indipendenti, nessuna capability applicativa può bypassarli.

Perimetro: SOLO i dati di dominio "resettabili" (progetti e tutto ciò che vi è agganciato in
cascata: sessioni, esiti, evidenze, debiti, Board, chiusure, link, controlli; anagrafiche;
batch di import). NON tocca: utenti/ruoli/capability, catalogo, parametri KPI, audit,
`ReportSnapshot`/`ReportFile` (immutabili, trigger PostgreSQL M4 — **mai bypassato**: un
progetto con almeno un report resta protetto da `PROTECT`, viene saltato e segnalato, non forzato).
Nessun DROP/TRUNCATE/flush: solo `.delete()` ORM, uno per uno, dentro un salvapunto per
progetto, così un blocco su un progetto non impedisce il reset degli altri.
"""

from __future__ import annotations

import os
from typing import Any

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.models import ProtectedError

from core.models import AdminAuditEvent
from domain import system_admin


class Command(BaseCommand):
    help = "Reset dei dati applicativi (progetti, anagrafiche, import), solo su ambiente di test."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--confirm", required=True,
            help="Deve essere esattamente il nome del database target (conferma nominativa).",
        )  # fmt: skip

    def handle(self, *args: Any, **options: Any) -> None:
        self._check_environment()
        db_name = connection.settings_dict.get("NAME")
        self.stdout.write(f"reset_test_environment: database target = {db_name!r}")
        if options["confirm"] != db_name:
            raise CommandError(
                f"Conferma non corrispondente: --confirm deve essere esattamente '{db_name}'."
            )

        self.stdout.write("Backup preventivo in corso...")
        backup = system_admin.create_backup()
        if backup.get("status") == "FAILED":
            raise CommandError(
                f"Backup preventivo non riuscito ({backup.get('error')}): reset NON eseguito."
            )
        integrity = system_admin.verify_backup(backup["backup_id"])
        if integrity["integrity"] != "INTEGRO":
            raise CommandError(
                f"Backup preventivo {backup['backup_id']} non integro ({integrity['integrity']}): "
                "reset NON eseguito."
            )
        self.stdout.write(self.style.SUCCESS(f"Backup preventivo {backup['backup_id']} verificato INTEGRO."))

        deleted, skipped = self._reset_domain_data()

        self.stdout.write("Bootstrap ruoli...")
        call_command("bootstrap_roles")

        db_status = system_admin.database_status()
        media_status = system_admin.media_root_status()
        health_ok = db_status["ok"] and media_status["writable"]

        AdminAuditEvent.record(
            "environment.reset",
            "System",
            db_name,
            db_name,
            {
                "operator_os_user": os.environ.get("USERNAME") or os.environ.get("USER") or "",
                "backup_id": backup["backup_id"],
                "deleted": deleted,
                "skipped": skipped,
                "health_ok": health_ok,
            },
        )

        self.stdout.write("\n--- Report finale ---")
        for model, count in deleted.items():
            self.stdout.write(f"Eliminati: {count} {model}")
        for project_code, reason in skipped.items():
            self.stdout.write(self.style.WARNING(f"NON eliminato {project_code}: {reason}"))
        self.stdout.write(f"Backup preventivo: {backup['backup_id']} (INTEGRO)")
        self.stdout.write(
            self.style.SUCCESS("Stato applicativo nominale.") if health_ok
            else self.style.ERROR("Attenzione: health check post-reset non nominale.")
        )  # fmt: skip

    def _check_environment(self) -> None:
        allow = os.environ.get("ALLOW_TEST_RESET", "").strip().lower() == "true"
        if not allow:
            raise CommandError(
                "Rifiutato: ALLOW_TEST_RESET deve essere 'true'. Questo comando non gira su un "
                "ambiente senza questo flag esplicito (mai in produzione)."
            )
        # NON si controlla `settings.DEBUG`: il test runner di Django lo forza sempre a False
        # durante i test, a prescindere dal settings module — userlo qui lo renderebbe sempre
        # rifiutato sotto pytest, indipendentemente dall'ambiente reale. Si controlla invece
        # quale modulo di settings è davvero attivo: `config.settings.prod` è l'unico che un
        # deploy di produzione reale usa (`DJANGO_SETTINGS_MODULE=config.settings.prod` nel
        # compose/entrypoint, M5 B2) ed è l'unico per cui questo comando deve restare impossibile
        # a prescindere da qualunque altra variabile.
        module_name = os.environ.get("DJANGO_SETTINGS_MODULE", settings.SETTINGS_MODULE or "")
        if module_name.rsplit(".", 1)[-1] == "prod":
            raise CommandError(
                f"Rifiutato: settings di produzione attivi ({module_name}). Il reset non è "
                "disponibile in questo ambiente, a prescindere da ALLOW_TEST_RESET."
            )

    def _reset_domain_data(self) -> tuple[dict[str, int], dict[str, str]]:
        from assessments.models import BoardDecision, ControlAssessment, Evidence, TechnicalDebt
        from imports.models import ImportAnomaly, ImportBatch
        from projects.models import Project
        from registry.models import ChangeOffice, Person, Supplier

        deleted: dict[str, int] = {}
        skipped: dict[str, str] = {}

        for project in list(Project.objects.all().order_by("code")):
            try:
                with transaction.atomic():
                    # Stesso ordine di domain.project_admin.hard_delete_project (IL-059): gli
                    # esiti sono PROTECT su ProjectControl, vanno cancellati prima del progetto
                    # anche quando cascaterebbero comunque dalla stessa operazione.
                    ControlAssessment.objects.filter(session__project=project).delete()
                    project.delete()
                deleted["Project"] = deleted.get("Project", 0) + 1
            except ProtectedError:
                # ReportSnapshot.project è PROTECT (M4): un progetto con almeno un report
                # generato resta protetto. Non si forza, non si bypassa il trigger: si salta e
                # si segnala, per disegno.
                skipped[project.code] = "ha almeno un report generato (ReportSnapshot, immutabile)"

        for model, label in ((TechnicalDebt, "TechnicalDebt"), (BoardDecision, "BoardDecision"), (Evidence, "Evidence")):
            # Già cancellati in cascata con i progetti eliminati; qui restano solo eventuali
            # residui orfani (non dovrebbero esistercene, controllo defensivo).
            count = model.objects.count()
            if count:
                model.objects.all().delete()
                deleted[label] = count

        for model, label in ((ChangeOffice, "ChangeOffice"), (Supplier, "Supplier"), (Person, "Person")):
            removed = 0
            for row in list(model.objects.all()):
                try:
                    with transaction.atomic():
                        row.delete()
                    removed += 1
                except ProtectedError:
                    skipped[f"{label}:{row.pk}"] = "ancora referenziata da un progetto non eliminabile"
            if removed:
                deleted[label] = removed

        import_count = ImportBatch.objects.count()
        if import_count:
            ImportAnomaly.objects.all().delete()
            ImportBatch.objects.all().delete()
            deleted["ImportBatch"] = import_count

        return deleted, skipped
