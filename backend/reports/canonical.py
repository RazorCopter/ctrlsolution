"""JSON canonico e hash del payload degli snapshot dei report.

Regole (versione `CANONICAL_VERSION`): chiavi ordinate, nessuno spazio, UTF-8 senza escape, date ISO,
`Decimal` come stringa decimale, UUID come stringa, **nessun float** (non hanno rappresentazione
canonica stabile: si usano interi o stringhe), `NaN`/`Infinity` vietati. Il risultato non dipende
dall'ordine di inserimento né dalla normalizzazione di `jsonb` di PostgreSQL.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import uuid
from collections.abc import Mapping
from decimal import Decimal
from typing import Any

CANONICAL_VERSION = 1


def to_jsonable(value: Any) -> Any:
    """Converte ricorsivamente in tipi JSON (str, int, bool, None, list, dict)."""
    if value is None or isinstance(value, bool | int):
        return value
    if isinstance(value, float):
        raise TypeError("I float non sono ammessi nel payload canonico: usare interi o stringhe.")
    if isinstance(value, str):
        return str(value)
    if isinstance(value, dt.datetime):
        return value.isoformat()
    if isinstance(value, dt.date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, Mapping):
        out: dict[str, Any] = {}
        for key, item in value.items():
            if not isinstance(key, str):
                key = str(to_jsonable(key))
            out[key] = to_jsonable(item)
        return out
    if isinstance(value, set | frozenset):
        return sorted((to_jsonable(v) for v in value), key=lambda v: json.dumps(v, sort_keys=True))
    if isinstance(value, list | tuple):
        return [to_jsonable(v) for v in value]
    raise TypeError(f"Tipo non serializzabile nel payload canonico: {type(value).__name__}")


def canonical_dumps(value: Any) -> str:
    return json.dumps(
        to_jsonable(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )


def payload_sha256(value: Any) -> str:
    return hashlib.sha256(canonical_dumps(value).encode("utf-8")).hexdigest()
