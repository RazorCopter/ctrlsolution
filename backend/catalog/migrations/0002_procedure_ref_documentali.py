"""IL-004: DOC-01/DOC-02 appartengono alla procedura PIA 02.05 (gli altri restano PIA 02.08).

Correzione di un metadato su una versione già PUBLISHED: è l'unica deroga voluta alla
regola R6 (decisione approvata in M1->M2a). Si usa `QuerySet.update()` su modelli storici, che
non passa dal `save()` custom di `ControlDefinition` (quello che applica R6 a livello di app).
Su un DB nuovo il catalogo non esiste ancora: il seed (`post_migrate`) nasce già corretto.
"""

from django.db import migrations

DOCUMENTAL_CODES = ("DOC-01", "DOC-02")


def forwards(apps, schema_editor):
    ControlDefinition = apps.get_model("catalog", "ControlDefinition")
    ControlDefinition.objects.filter(
        catalog_version__code="2026.1", key__code__in=DOCUMENTAL_CODES
    ).update(procedure_ref="PIA 02.05")


def backwards(apps, schema_editor):
    ControlDefinition = apps.get_model("catalog", "ControlDefinition")
    ControlDefinition.objects.filter(
        catalog_version__code="2026.1", key__code__in=DOCUMENTAL_CODES
    ).update(procedure_ref="PIA 02.08")


class Migration(migrations.Migration):
    dependencies = [("catalog", "0001_initial")]

    operations = [migrations.RunPython(forwards, backwards)]
