from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _bootstrap(sender, **kwargs) -> None:
    """Gruppi dei 4 ruoli e riga KPI: idempotente, eseguito dopo ogni migrate."""
    from core import roles
    from core.models import KpiSettings

    roles.ensure_groups()
    KpiSettings.get_solo()


class CoreConfig(AppConfig):
    name = "core"
    verbose_name = "Impostazioni e infrastruttura"

    def ready(self) -> None:
        post_migrate.connect(_bootstrap, sender=self)
