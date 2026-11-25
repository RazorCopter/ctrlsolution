"""Catalogo seed 2026.1: i 15 controlli del template Excel, con refusi corretti.

Il testo originale (foglio `Controlli Template`) contiene refusi ("Patten", "predisponsto",
"evidenzA", "atttivato", "incidend", "inftrastrutturale"): qui il testo integrale è corretto.
L'importer mappa le righe 6..20 degli sheet su questi codici per posizione e verifica che
scopo e priorità coincidano (anomalia IMP-17 altrimenti).
"""

from __future__ import annotations

from dataclasses import dataclass

from django.db import transaction

CATALOG_CODE = "2026.1"
PROCEDURE_REF = "PIA 02.08"
CHANGELOG = "Versione iniziale: 15 controlli del template Excel ControlliSolution_2026."

A, D, P, R = "ADERENZA", "DOCUMENTALE", "PRESIDIO", "RESILIENZA"
B, NB = "BLOCCANTE", "NON_BLOCCANTE"


@dataclass(frozen=True)
class SeedControl:
    code: str
    title: str
    scope: str
    priority: str
    full_text: str
    evidence_required: bool = False
    procedure_ref: str = PROCEDURE_REF  # IL-004: DOC-01/DOC-02 = PIA 02.05, gli altri PIA 02.08

    @property
    def sheet_row(self) -> int:
        return 6 + SEED_2026_1.index(self)


SEED_2026_1: tuple[SeedControl, ...] = (
    SeedControl(
        "AA-01",
        "Conformità Application Module nel SD",
        A,
        NB,
        "Conformità Application Module nel SD. Si certifica che a fine progetto non esistono "
        "application module/applicazioni in censimento pending.",
    ),
    SeedControl(
        "AA-02",
        "Aderenza della progettazione a Pattern e Linee guida",
        A,
        B,
        "Verifica aderenza della progettazione con il Catalogo dei Pattern Architetturali e "
        "le Linee guida.",
    ),
    SeedControl(
        "AA-03",
        "Aderenza dell'implementazione agli ADR",
        A,
        B,
        "Verifica aderenza della implementazione con gli ADR (Architectural Decision Record).",
    ),
    SeedControl(
        "AA-04",
        "Gestione degli errori di integrazione",
        A,
        NB,
        "Verificare la corretta gestione delle casistiche di errore connesse all'integrazione "
        "delle nuove componenti.",
    ),
    SeedControl(
        "AA-05",
        "Effetti dell'indisponibilità di una componente",
        A,
        NB,
        "Valutazione degli effetti derivanti dall'indisponibilità di una componente e delle "
        "relative strategie di gestione.",
    ),
    SeedControl(
        "AA-06",
        "Resilienza e fallback delle integrazioni",
        A,
        NB,
        "Verifica della resilienza dell'architettura e dell'efficacia dei meccanismi di "
        "fallback associati all'integrazione delle nuove componenti.",
    ),
    SeedControl(
        "DOC-01",
        "Completamento TE210",
        D,
        NB,
        "Check completamento TE210. Far aprire una SOLA rfc di tipo documentazione, oggetto "
        '"documentazione di progetto". Usare questa rfc nella merge request su master di '
        "tutti i TE210/TF100.",
        procedure_ref="PIA 02.05",
    ),
    SeedControl(
        "DOC-02",
        "Completamento TF100",
        D,
        NB,
        "Check completamento TF100. Far aprire una SOLA rfc di tipo documentazione, oggetto "
        '"documentazione di progetto". Usare questa rfc nella merge request su master di '
        "tutti i TE210/TF100.",
        procedure_ref="PIA 02.05",
    ),
    SeedControl(
        "PRE-01",
        "Dashboard di monitoraggio applicativo",
        P,
        B,
        "È stata predisposta una Dashboard di Monitoraggio applicativo per la nuova "
        "funzionalità/tecnologia ed è stato coinvolto l'ufficio IT Service Operations per il "
        "monitoraggio infrastrutturale e ITUS per la gestione applicazioni (sia Data Platform "
        "che Applicazioni operative di Sede/Rete/Clienti)? Chiedere una evidenza (verbale, "
        "minuta, mail di condivisione).",
        True,
    ),
    SeedControl(
        "PRE-02",
        "Gestione operativa con IT Service Operations",
        P,
        B,
        "Per la gestione operativa della nuova funzionalità è stato coinvolto l'ufficio IT "
        "Service Operations? È stato attivato il processo per la gestione operativa / "
        "ticketing / incident con ITSO? Chiedere una evidenza (verbale, minuta, mail di "
        "condivisione).",
        True,
    ),
    SeedControl(
        "PRE-03",
        "Raccolta log sul sistema centrale",
        P,
        NB,
        "La nuova funzionalità introdotta nel progetto raccoglie i log sul sistema centrale "
        "di log management?",
    ),
    SeedControl(
        "PRE-04",
        "AM e monitoraggio delle soluzioni cloud",
        P,
        B,
        "Per le applicazioni sviluppate con tecnologie in cloud, quale ufficio e quale "
        "fornitore avrà in gestione l'AM e il monitoraggio della soluzione implementata?",
    ),
    SeedControl(
        "PRE-05",
        "Applicazioni in stato Installed su CMDB",
        P,
        B,
        "Verifica che tutte le nuove applicazioni censite in fase progettuale siano in stato "
        '"Installed" su CMDB prima del rilascio in produzione. Se l\'applicazione non è in '
        "stato Installed non è possibile aprire incident.",
    ),
    SeedControl(
        "RES-01",
        "Sostenibilità del carico con ITTM",
        R,
        B,
        "È stata verificata con ITTM la sostenibilità di un eventuale aumento di carico (di "
        "qualsiasi tipo: infrastruttura, db, ecc.) nuovo introdotto sulle infrastrutture?",
    ),
    SeedControl(
        "RES-02",
        "Test di carico, performance e stress",
        R,
        B,
        "ITTM o il gruppo di lavoro ha indicato la necessità di eseguire test di carico, "
        "performance, stress sulle infrastrutture? Se previsti, sono stati eseguiti prima "
        "del rilascio in produzione?",
    ),
)

SCOPE_LABEL_TO_CODE = {
    "aderenza architetturale": A,
    "documentale": D,
    "presidio": P,
    "resilienza": R,
}


@transaction.atomic
def ensure_catalog_2026_1():
    """Crea (idempotente) la versione 2026.1 e la pubblica. Restituisce la versione."""
    from catalog.models import CatalogVersion, ControlDefinition, ControlKey

    version, created = CatalogVersion.objects.get_or_create(
        code=CATALOG_CODE, defaults={"changelog": CHANGELOG}
    )
    if created or version.status == CatalogVersion.Status.DRAFT:
        for order, item in enumerate(SEED_2026_1, start=1):
            key, _ = ControlKey.objects.get_or_create(code=item.code)
            ControlDefinition.objects.get_or_create(
                catalog_version=version,
                key=key,
                defaults={
                    "title": item.title,
                    "full_text": item.full_text,
                    "scope": item.scope,
                    "priority": item.priority,
                    "procedure_ref": item.procedure_ref,
                    "evidence_required": item.evidence_required,
                    "sort_order": order,
                },
            )
        if version.status == CatalogVersion.Status.DRAFT:
            version.publish()
    return version
