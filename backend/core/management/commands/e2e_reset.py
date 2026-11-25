"""`manage.py e2e_reset`: prepara un database dedicato ai test E2E Playwright.

Crea (se manca) il database `<nome>_e2e`, applica le migrazioni, svuota i dati e ricrea i
dati di base (gruppi, catalogo 2026.1 via `post_migrate`) più gli utenti demo e una piccola
anagrafica. Rifiuta di lavorare su qualunque database il cui nome non finisca in `_e2e`:
non può toccare i dati di sviluppo.
"""

from __future__ import annotations

import psycopg
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from psycopg import sql

from registry.models import ChangeOffice, Person, Supplier


class Command(BaseCommand):
    help = "Reset del DB E2E (solo database con nome *_e2e)."

    def handle(self, *args, **options) -> None:
        db = settings.DATABASES["default"]
        name = db["NAME"]
        if not name.endswith("_e2e"):
            raise CommandError(f"Rifiuto di resettare «{name}»: il database E2E deve finire in _e2e.")
        if not settings.DEBUG:
            raise CommandError("Il reset E2E è ammesso solo con DEBUG=True.")

        with psycopg.connect(
            dbname="postgres",
            user=db["USER"],
            password=db["PASSWORD"],
            host=db["HOST"],
            port=db["PORT"],
            autocommit=True,
        ) as conn:
            exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone()
            if not exists:
                conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
                self.stdout.write(f"Creato database {name}")

        call_command("migrate", interactive=False, verbosity=0)
        call_command("flush", interactive=False, verbosity=0)  # riemette post_migrate: gruppi + catalogo
        call_command("seed_demo_users", verbosity=0)

        supplier = Supplier.objects.create(name="Fornitore E2E")
        ChangeOffice.objects.create(name="Ufficio E2E Data & BI", kind=ChangeOffice.Kind.INTERNO)
        ChangeOffice.objects.create(name="Ufficio E2E Canali Digitali", kind=ChangeOffice.Kind.INTERNO)
        ChangeOffice.objects.create(
            name="Fornitore E2E - Delivery", kind=ChangeOffice.Kind.FORNITORE, supplier=supplier
        )
        Person.objects.create(full_name="Paola E2E", kind=Person.Kind.PM)
        self.stdout.write(self.style.SUCCESS(f"Database {name} pronto."))
