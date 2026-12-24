from .base import *  # noqa: F403

SECRET_KEY = SECRET_KEY or "local-only-not-secret"  # noqa: F405
DEBUG = True
ALLOWED_HOSTS = ["*"]
