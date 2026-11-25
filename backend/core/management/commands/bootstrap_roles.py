"""`manage.py bootstrap_roles`: crea i 4 gruppi ruolo (idempotente)."""

from django.core.management.base import BaseCommand

from core import roles


class Command(BaseCommand):
    help = "Crea i gruppi dei 4 ruoli applicativi."

    def handle(self, *args, **options) -> None:
        for group in roles.ensure_groups():
            self.stdout.write(group.name)
