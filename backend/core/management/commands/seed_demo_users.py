"""`manage.py seed_demo_users`: un utente per ruolo, SOLO per sviluppo locale (Q1)."""

from __future__ import annotations

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError

from core import roles

DEMO_PASSWORD = "ArchGate-Demo-2026!"
DEMO_USERS = (
    ("demo.architect", "Demo", "Architect", roles.SOLUTION_ARCHITECT),
    ("demo.lead", "Demo", "Lead", roles.LEAD_SOLUTION),
    ("demo.monitoraggio", "Demo", "Monitoraggio", roles.MONITORAGGIO),
    ("demo.admin", "Demo", "Admin", roles.ADMIN),
)


class Command(BaseCommand):
    help = "Crea/aggiorna gli utenti demo (uno per ruolo). Rifiutato se DEBUG è spento."

    def handle(self, *args, **options) -> None:
        # M5 B1: nessuna via di bypass (niente --force). Password nota: SOLO con DEBUG=True.
        # In produzione DEBUG=False e' imposto da settings.prod, quindi il comando e' sempre
        # rifiutato a prescindere dagli argomenti passati (vedi test_m5_demo_users_production).
        if not settings.DEBUG:
            raise CommandError(
                "Utenti demo con password nota: comando disabilitato quando DEBUG=False "
                "(produzione). Nessun argomento puo' forzare l'esecuzione."
            )
        roles.ensure_groups()
        User = get_user_model()
        for username, first, last, role in DEMO_USERS:
            user, _ = User.objects.get_or_create(
                username=username, defaults={"first_name": first, "last_name": last}
            )
            user.set_password(DEMO_PASSWORD)
            user.is_active = True
            user.save()
            user.groups.set([Group.objects.get(name=role)])
            self.stdout.write(f"{username:20s} {role}")
        self.stdout.write(self.style.SUCCESS(f"Password demo: {DEMO_PASSWORD}"))
