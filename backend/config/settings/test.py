"""Impostazioni per pytest: hashing veloce, throttling di login non limitante, niente log."""

from .dev import *  # noqa: F403

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_THROTTLE_CLASSES": [],
    "DEFAULT_THROTTLE_RATES": {"login": "10000/min"},
}
LOGGING = {"version": 1, "disable_existing_loggers": False, "root": {"handlers": []}}
