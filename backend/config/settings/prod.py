"""Produzione: dietro reverse proxy nginx con TLS.

M5 B1: la configurazione incompleta deve fallire al bootstrap (import di questo modulo),
non produrre errori CSRF/sessione difficili da diagnosticare a runtime. Vedi
``backend/tests/test_m5_production_settings.py``.
"""

from django.core.exceptions import ImproperlyConfigured

from config.env import env, env_bool, env_list

from .base import *  # noqa: F403

DEBUG = False
SECRET_KEY = env("DJANGO_SECRET_KEY", required=True)

# ALLOWED_HOSTS e CSRF_TRUSTED_ORIGINS hanno un default permissivo/vuoto in base.py (comodo per i
# test): in produzione vanno dichiarati esplicitamente, altrimenti l'app si rifiuta di partire
# invece di rispondere con 400/errori CSRF difficili da diagnosticare.
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS")
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured(
        "DJANGO_ALLOWED_HOSTS e' obbligatoria in produzione (nessun default permissivo)."
    )

CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")
if not CSRF_TRUSTED_ORIGINS:
    raise ImproperlyConfigured(
        "CSRF_TRUSTED_ORIGINS e' obbligatoria in produzione (nessun default)."
    )

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True
SESSION_COOKIE_SECURE = env_bool("COOKIE_SECURE", True)
CSRF_COOKIE_SECURE = env_bool("COOKIE_SECURE", True)
SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
# M5 Fase 1, decisione approvata: NIENTE preload (iscrizione irreversibile del dominio). Non
# rendere configurabile da env: deve restare False finche' non c'e' una decisione esplicita
# diversa in una milestone futura.
SECURE_HSTS_PRELOAD = False
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
# MAX_UPLOAD_BYTES era rimasto al default di base.py (25MB): qui si allinea esplicitamente ai
# limiti Django sotto, cosi' il controllo applicativo sulle evidenze (EvidenceInputSerializer) e
# i limiti di parsing della richiesta concordano.
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
# Era [".xlsx", ".pdf", ".json", ".csv"]: residuo copiato (verosimilmente da supplier-ledger).
# L'unico uso reale (`api/import_views.py`) e' l'endpoint di import Excel, che accetta solo
# `.xlsx` anche in sviluppo (`base.py`): ampliare la whitelist in produzione senza una ragione
# applicativa e' un errore di configurazione, non una scelta voluta. Vedi `test_m5_production_settings.py`.
ALLOWED_UPLOAD_EXTENSIONS = [".xlsx"]

# Frontend e backend restano same-origin dietro lo stesso reverse proxy (B2): nessuna origin CORS
# permissiva ne' credenziali CORS in produzione (il browser non ne ha bisogno same-origin).
CORS_ALLOWED_ORIGINS: list[str] = []
CORS_ALLOW_CREDENTIALS = False
