"""Healthcheck: usato dai container Docker e dal reverse proxy.

M5 B2: estende il controllo DB con MEDIA_ROOT (presenza + scrivibilità). Nessun dettaglio
interno nella risposta (niente path assoluti, niente eccezione completa): solo nome del
controllo ed esito, coerente con l'error disclosure testato in M5 B1.
"""

from __future__ import annotations

import uuid
from pathlib import Path

from django.conf import settings
from django.db import connection
from django.http import HttpRequest, JsonResponse

from core import APP_VERSION


def _check_database() -> tuple[bool, str]:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return True, "ok"
    except Exception:
        return False, "errore"


def _check_media_root() -> tuple[bool, str]:
    media_root = Path(settings.MEDIA_ROOT)
    try:
        media_root.mkdir(parents=True, exist_ok=True)
        probe = media_root / f".health-{uuid.uuid4().hex}"
        probe.write_bytes(b"ok")
        probe.unlink()
        return True, "ok"
    except Exception:
        return False, "errore"


def health(request: HttpRequest) -> JsonResponse:
    checks: dict[str, str] = {}
    ok = True
    for name, checker in (("database", _check_database), ("media_root", _check_media_root)):
        passed, detail = checker()
        checks[name] = detail
        ok = ok and passed
    return JsonResponse(
        {"status": "ok" if ok else "degraded", "version": APP_VERSION, "checks": checks},
        status=200 if ok else 503,
    )
