"""Tests run on SQLite in memory, which is quick and needs no Docker. Production is Postgres, so run them there too
before a release, with the `db` container up: `TEST_POSTGRES=1 uv run pytest`."""

import os

from .base import *  # noqa: F403

if not os.environ.get("TEST_POSTGRES"):
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}

SECRET_KEY = "testing"
ALLOWED_HOSTS = ["*"]
SITE_URL = "https://sales.test"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
CELERY_BROKER_URL = ""
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
# No real key may reach a test run.
OPENROUTER_API_KEY = ""
REOON_API_KEY = ""
YOUTUBE_API_KEY = ""
APIFY_API_KEY = ""
ICYPEAS_API_KEY = ""
X_BEARER_TOKEN = ""
GOOGLE_CLIENT_ID = ""
GOOGLE_CLIENT_SECRET = ""
DODO_API_KEY = ""
DODO_PRODUCT_ID = ""
BREVO_API_KEY = "test-key"
MAIL_FROM = "hello@sales.test"
MAIL_ENABLED = True
