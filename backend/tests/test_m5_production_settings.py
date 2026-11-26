"""M5 B1 · configurazione di produzione verificata da test, non solo da lettura del codice.

`config.settings.prod` è un modulo Python semplice (nessun `django.setup()` richiesto per
leggerne gli attributi): lo importiamo "a freddo" con variabili d'ambiente controllate, per
verificare sia i valori sia il fail-fast quando una variabile obbligatoria manca.

Nota tecnica: il repository di sviluppo ha un `.env` reale (`REPO_DIR/.env`, gitignored) che
`config.env.load_dotenv` carica con `setdefault` — non sovrascrive variabili già presenti
nell'ambiente. Per simulare "variabile non impostata" in modo deterministico (indipendente
da cosa contiene l'`.env` locale) le si imposta a stringa vuota invece di rimuoverle: `setdefault`
non tocca una chiave già presente, anche vuota, e `env()`/`env_list()` trattano la stringa vuota
come assente.
"""

from __future__ import annotations

import sys

import pytest

REQUIRED_PROD_ENV = {
    "DJANGO_SECRET_KEY": "una-chiave-segreta-lunga-e-casuale-di-produzione",
    "DJANGO_ALLOWED_HOSTS": "controlli.esempio.bancamediolanum.it",
    "CSRF_TRUSTED_ORIGINS": "https://controlli.esempio.bancamediolanum.it",
}


def _fresh_import(module_name: str):
    """Importa `module_name` ignorando ogni copia già in cache (anche dei moduli base)."""
    for name in list(sys.modules):
        if name == module_name or name.startswith("config.settings") or name == "config.env":
            del sys.modules[name]
    import importlib

    return importlib.import_module(module_name)


@pytest.fixture
def prod_env(monkeypatch):
    """Ambiente minimo valido per `config.settings.prod`; i singoli test lo alterano."""
    for key, value in REQUIRED_PROD_ENV.items():
        monkeypatch.setenv(key, value)
    # Valori che l'.env locale potrebbe impostare per lo sviluppo: isolati esplicitamente così
    # il test non dipende da cosa c'è nell'.env di chi lo esegue.
    for key in ("COOKIE_SECURE", "SECURE_SSL_REDIRECT", "CORS_ALLOWED_ORIGINS"):
        monkeypatch.delenv(key, raising=False)
    yield
    for name in list(sys.modules):
        if name.startswith("config.settings") or name == "config.env":
            del sys.modules[name]


def test_produzione_fallisce_senza_secret_key(prod_env, monkeypatch):
    monkeypatch.setenv("DJANGO_SECRET_KEY", "")  # "" = non impostata (vedi nota del modulo)
    with pytest.raises(Exception) as exc_info:
        _fresh_import("config.settings.prod")
    assert "DJANGO_SECRET_KEY" in str(exc_info.value)


def test_produzione_fallisce_senza_allowed_hosts(prod_env, monkeypatch):
    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "")
    with pytest.raises(Exception) as exc_info:
        _fresh_import("config.settings.prod")
    assert "ALLOWED_HOSTS" in str(exc_info.value)


def test_produzione_fallisce_senza_csrf_trusted_origins(prod_env, monkeypatch):
    monkeypatch.setenv("CSRF_TRUSTED_ORIGINS", "")
    with pytest.raises(Exception) as exc_info:
        _fresh_import("config.settings.prod")
    assert "CSRF_TRUSTED_ORIGINS" in str(exc_info.value)


def test_produzione_valori_di_sicurezza(prod_env):
    """Ogni voce del checklist B1-A, letta dal modulo realmente caricato."""
    prod = _fresh_import("config.settings.prod")

    assert prod.DEBUG is False
    assert prod.SECRET_KEY and prod.SECRET_KEY != "dev-only-insecure-key-change-me"
    assert prod.ALLOWED_HOSTS == ["controlli.esempio.bancamediolanum.it"]
    assert prod.CSRF_TRUSTED_ORIGINS == ["https://controlli.esempio.bancamediolanum.it"]

    assert prod.SESSION_COOKIE_SECURE is True
    assert prod.SESSION_COOKIE_HTTPONLY is True
    assert prod.CSRF_COOKIE_SECURE is True
    assert prod.SESSION_COOKIE_SAMESITE == "Lax"
    assert prod.CSRF_COOKIE_SAMESITE == "Lax"

    assert prod.SECURE_SSL_REDIRECT is True
    assert prod.SECURE_HSTS_SECONDS > 0
    assert prod.SECURE_HSTS_INCLUDE_SUBDOMAINS is True
    # Decisione M5 Fase 1 approvata: NO preload, nessuna iscrizione irreversibile del dominio.
    assert prod.SECURE_HSTS_PRELOAD is False
    assert prod.SECURE_CONTENT_TYPE_NOSNIFF is True
    assert prod.X_FRAME_OPTIONS == "DENY"

    # Frontend/backend restano same-origin dietro lo stesso reverse proxy (B2): nessuna origin
    # CORS permissiva e nessuna credenziale CORS necessaria.
    assert prod.CORS_ALLOWED_ORIGINS == []
    assert prod.CORS_ALLOW_CREDENTIALS is False

    # Limiti di upload coerenti fra il controllo applicativo (evidenze) e il parsing Django.
    assert prod.MAX_UPLOAD_BYTES == 10 * 1024 * 1024
    assert prod.DATA_UPLOAD_MAX_MEMORY_SIZE == prod.MAX_UPLOAD_BYTES
    assert prod.FILE_UPLOAD_MAX_MEMORY_SIZE == prod.MAX_UPLOAD_BYTES

    # Nessun setting di sviluppo/demo attivo: niente ALLOWED_HOSTS="*", niente DEBUG True.
    assert "*" not in prod.ALLOWED_HOSTS

    # L'unico uso reale di ALLOWED_UPLOAD_EXTENSIONS (api/import_views.py) e' l'import Excel:
    # un residuo di configurazione (`.pdf`/`.json`/`.csv`, copiato da un altro progetto) l'aveva
    # ampliata senza motivo applicativo. Corretto in M5 B1.
    assert prod.ALLOWED_UPLOAD_EXTENSIONS == [".xlsx"]


def test_produzione_cookie_secure_disattivabile_solo_esplicitamente(prod_env, monkeypatch):
    """`COOKIE_SECURE=False` resta possibile (ambiente di test dietro proxy senza TLS reale),
    ma il default senza la variabile è sempre `True`: nessuna disattivazione silenziosa."""
    prod_default = _fresh_import("config.settings.prod")
    assert prod_default.SESSION_COOKIE_SECURE is True

    monkeypatch.setenv("COOKIE_SECURE", "false")
    prod_explicit = _fresh_import("config.settings.prod")
    assert prod_explicit.SESSION_COOKIE_SECURE is False
