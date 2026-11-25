from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _seed(sender, **kwargs) -> None:
    """Pubblica (idempotente) il catalogo seed 2026.1 dopo ogni migrate."""
    from catalog.seed import ensure_catalog_2026_1

    ensure_catalog_2026_1()


class CatalogConfig(AppConfig):
    name = "catalog"
    verbose_name = "Catalogo controlli"

    def ready(self) -> None:
        post_migrate.connect(_seed, sender=self)
