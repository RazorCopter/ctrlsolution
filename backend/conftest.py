"""Configurazione condivisa dei test."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest
from django.conf import settings
from django.contrib.auth.models import Group, User
from rest_framework.test import APIClient

from core import roles

XLSX = Path(settings.CONTROLLI_XLSX)
AS_OF = dt.date(2026, 11, 25)  # data dell'analisi M0 e del PDF Power BI
PASSWORD = "password-lunga-123"


def pytest_collection_modifyitems(config, items) -> None:
    """Salta i test `xlsx` se il file Excel reale non è presente (non è versionato)."""
    if XLSX.is_file():
        return
    skip = pytest.mark.skip(reason=f"Excel assente: {XLSX}")
    for item in items:
        if "xlsx" in item.keywords:
            item.add_marker(skip)


@pytest.fixture
def xlsx_path() -> Path:
    return XLSX


@pytest.fixture
def as_of() -> dt.date:
    return AS_OF


@pytest.fixture
def make_user(db):
    roles.ensure_groups()

    def _make(username: str, role: str | None, **extra) -> User:
        user = User.objects.create_user(username, password=PASSWORD, **extra)
        if role:
            user.groups.add(Group.objects.get(name=role))
        return user

    return _make


@pytest.fixture
def users(make_user) -> dict[str, User]:
    """Un utente per ciascuno dei 4 ruoli."""
    return {role: make_user(f"u_{role}", role) for role in roles.ALL_ROLES}


@pytest.fixture
def api(db) -> APIClient:
    return APIClient()


@pytest.fixture
def api_as(users):
    def _client(role: str) -> APIClient:
        client = APIClient()
        client.force_login(users[role])
        return client

    return _client


@pytest.fixture
def imported(db, xlsx_path, as_of):
    """Esegue l'import completo sul DB di test."""
    from importers.controlli_apply import run_import

    result = run_import(xlsx_path, as_of=as_of)
    # IL-042: l'import crea i debiti con created_at = ora dell'esecuzione; i valori di riferimento sono
    # riferiti ad `as_of` (25/11/2026), quindi li si data a quel giorno per non dipendere dall'orologio.
    from assessments.models import TechnicalDebt

    stamp = dt.datetime.combine(as_of, dt.time(8, 0), tzinfo=dt.UTC)
    TechnicalDebt.objects.update(created_at=stamp)
    return result


# ── Censimento (M2a) ───────────────────────────────────────────────────────


@pytest.fixture
def today() -> dt.date:
    from domain.sessions import today as _today

    return _today()


@pytest.fixture
def registry(db):
    """Un ufficio, un PM e un fornitore per i censimenti di prova."""
    from registry.models import ChangeOffice, Person, Supplier

    return {
        "office": ChangeOffice.objects.create(name="Ufficio Prova", kind="INTERNO"),
        "pm": Person.objects.create(full_name="Paola Prova", kind="PM"),
        "supplier": Supplier.objects.create(name="Fornitore Prova"),
    }


@pytest.fixture
def census_data(registry, today, users):
    """Dati validi per `domain.census.create_project`; 2 controlli non applicabili motivati."""
    from catalog.models import CatalogVersion

    catalog = CatalogVersion.objects.get(code="2026.1")
    na = {d.key.code: d for d in catalog.definitions.select_related("key")}

    def build(**override):
        data = {
            "name": "Progetto Prova",
            "description": "Censimento di test",
            "change_office": registry["office"],
            "pm": registry["pm"],
            "owner": users[roles.SOLUTION_ARCHITECT],
            "co_architects": [],
            "suppliers": [registry["supplier"]],
            "catalog_version": catalog,
            "start_date": today,
            "golive_planned_date": today + dt.timedelta(days=90),
            "first_verification_date": today + dt.timedelta(days=14),
            "controls": [
                {"definition": na["RES-01"], "applicable": False, "na_reason": "Nessun nuovo carico"},
                {"definition": na["RES-02"], "applicable": False, "na_reason": "Nessun test richiesto"},
            ],
            "links": [{"kind": "RFC", "label": "RFC-1", "url": "https://example.org/rfc/1"}],
        }
        data.update(override)
        return data

    return build


@pytest.fixture
def project(census_data):
    from domain import census

    return census.create_project(census_data())
