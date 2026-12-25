from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403

for name in ("SECRET_KEY", "ALLOWED_HOSTS", "ENCRYPTION_KEYS", "REDIS_URL"):
    if not globals()[name]:
        raise ImproperlyConfigured(f"{name} must be set in production.")

if not SITE_URL.startswith("https://"):  # noqa: F405
    raise ImproperlyConfigured("SITE_URL must be the public https address, such as https://sales.example.com.")

# Serves the admin's styling, which runserver does by itself. Read from the packages, so nothing to collect.
MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")  # noqa: F405
WHITENOISE_USE_FINDERS = True

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
