"""Sviluppo locale: frontend Vite su un'altra porta, debug attivo."""

from config.env import env_list

from .base import *  # noqa: F403

DEBUG = True
ALLOWED_HOSTS = ["*"]
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:5173")
CORS_ALLOW_CREDENTIALS = True
# Il frontend Vite (8081, e 8181 per gli E2E) inoltra /api al backend: la verifica CSRF vede
# l'Origin del browser, che va dichiarato attendibile.
CSRF_TRUSTED_ORIGINS = env_list(
    "CSRF_TRUSTED_ORIGINS",
    "http://localhost:8081,http://127.0.0.1:8081,http://localhost:8181,http://127.0.0.1:8181",
)
