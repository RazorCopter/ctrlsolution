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

    def add_arguments(self, parser) -> None:
        parser.add_argument("--force", action="store_true", help="Consente l'esecuzione con DEBUG spento.")

    def handle(self, *args, **options) -> None:
        if not settings.DEBUG and not options["force"]:
            raise CommandError("Utenti demo con password nota: solo in sviluppo (DEBUG=True) o con --force.")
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
