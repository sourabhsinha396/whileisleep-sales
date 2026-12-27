import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env", override=False)

SECRET_KEY = os.environ.get("SECRET_KEY", "")
DEBUG = False
ALLOWED_HOSTS = [h for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h]

INSTALLED_APPS = [
    "config.apps.EveryTableAdminConfig",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "apps.accounts",
    "apps.workspaces",
    "apps.outreach",
    "apps.sending",
    "apps.videos",
    "apps.reddit",
    "apps.x",
    "apps.agents",
    "apps.billing",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # Before the apps' own, to change the admin's.
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "sales"),
        "USER": os.environ.get("POSTGRES_USER", "sales"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", "sales"),
        "HOST": os.environ.get("POSTGRES_HOST", "127.0.0.1"),
        "PORT": os.environ.get("POSTGRES_PORT", "5446"),
    }
}

AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]

# Lax is what protects the API, which is exempt from Django's CSRF tokens: the browser reaches it only
# through the frontend's /api rewrite, and another site's POST never carries this cookie.
SESSION_COOKIE_NAME = "sales_session"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 24 * 90

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_TZ = True
STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

ENCRYPTION_KEYS = [k for k in os.environ.get("ENCRYPTION_KEYS", "").split(",") if k]
OUTBOUND_ALLOW_PRIVATE_NETWORKS = False

# Reads a new customer's website. Unset: the first draft comes from the page's own title and description.
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
READING_MODEL = "anthropic/claude-haiku-5.5"
# Decides who a search for people looks for. Everything after depends on it, and it costs half a cent.
PLANNING_MODEL = "anthropic/claude-sonnet-5.6"

# The public address. Agents sign in and call the connector there.
SITE_URL = os.environ.get("SITE_URL", "http://localhost:3014").rstrip("/")

REDIS_URL = os.environ.get("REDIS_URL", "")
if REDIS_URL:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": f"{REDIS_URL}/0"}}
CELERY_BROKER_URL = f"{REDIS_URL}/1" if REDIS_URL else ""
CELERY_TASK_ALWAYS_EAGER = not REDIS_URL
CELERY_TASK_IGNORE_RESULT = True
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True

# Cleaning up, payments, and emails whose time has come. Nothing here may cost us money: that waits until someone opens
# the app.
CELERY_BEAT_SCHEDULE = {
    # Approved emails, from the customer's own account.
    "send-due": {"task": "apps.sending.tasks.send_due", "schedule": 60},
    "check-payments": {"task": "apps.billing.tasks.check_payments", "schedule": 60 * 15},
    "forget-old-videos": {"task": "apps.videos.tasks.forget_old_videos", "schedule": 60 * 60 * 24},
    "forget-old-posts": {"task": "apps.reddit.tasks.forget_old_posts", "schedule": 60 * 60 * 24},
    "forget-old-x-posts": {"task": "apps.x.tasks.forget_old_x_posts", "schedule": 60 * 60 * 24},
}

# Account emails, through Brevo. MAIL_FROM must be a sender Brevo has verified.
BREVO_API_KEY = os.environ.get("BREVO_API_KEY", "").strip()
MAIL_FROM = os.environ.get("MAIL_FROM", "").strip()
MAIL_FROM_NAME = os.environ.get("MAIL_FROM_NAME", "").strip() or "whileisleep sales"
MAIL_ENABLED = bool(BREVO_API_KEY and MAIL_FROM)
PASSWORD_RESET_TIMEOUT = 60 * 60

# Lets people connect the Google account their emails go out from. From console.cloud.google.com.
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()

# Asks new accounts to confirm their address, by email and in a bar in the app. Nothing depends on it.
CONFIRM_EMAILS = False

# The paid plan, sold through Dodo Payments. Live is https://live.dodopayments.com, with a key and product of its own.
DODO_BASE_URL = os.environ.get("DODO_BASE_URL", "").strip().rstrip("/") or "https://test.dodopayments.com"
DODO_API_KEY = os.environ.get("DODO_API_KEY", "").strip()
DODO_PRODUCT_ID = os.environ.get("DODO_PRODUCT_ID", "").strip()
# What billing_setup makes the product with. The pages say it too: frontend/src/lib/plan.ts.
PLAN_PRICE_CENTS = 1900

# Across every account. Six calls or so per new account.
AI_CALLS_PER_DAY = 400
FINDS_PER_DAY = 50
# What a paid account gets each month, over all its products, to spend on whatever it likes. The price is $19, and one
# customer may cost us at most 40% of that, $7.60. A credit costs us at most a cent: a subreddit is $0.034, a topic on X
# $0.05 and an account there $0.11. An email is about $0.01, and up to $0.02 with the ones we look for and don't find.
# YouTube is free, but Google gives us 100 searches a day for everyone together. AI adds about $0.15.
# The Plan page says what these can bring at most: change frontend/src/lib/plan.ts with them.
CREDITS_PER_MONTH = 750
# "companies" is for up to 5 of them where we know someone.
CREDITS = {
    "email": 2,
    "people": 2,
    "companies": 1,
    "check": 1,
    "subreddit": 4,
    "x_topic": 6,
    "x_account": 12,
    "youtube": 2,
}
# Emails the free plan can get, once.
FREE_EMAILS = 3
MAX_WORKSPACES = 10

# Checks guessed addresses for paid accounts.
REOON_API_KEY = os.environ.get("REOON_API_KEY", "")
# Finds people at companies, and their work email. $39 for 4,000 credits: 0.02 for a person, 1 for an email it finds.
ICYPEAS_API_KEY = os.environ.get("ICYPEAS_API_KEY", "").strip()
PEOPLE_SEARCHES_PER_DAY = 200
# Reads channels for paid accounts, up to this many calls a day in total.
YOUTUBE_API_KEY = os.environ.get("YOUTUBE_API_KEY", "")
YOUTUBE_CALLS_PER_DAY = 8000
# Reads Reddit for everyone, at about $0.03 a subreddit. This many a day in total.
APIFY_API_KEY = os.environ.get("APIFY_API_KEY", "").strip()
SUBREDDIT_READS_PER_DAY = 100
# New accounts a day that we fill with videos and Reddit posts, at up to about $0.12 each. Later ones start empty.
# Ours, for every customer. X takes half a cent for each post it returns.
X_BEARER_TOKEN = os.environ.get("X_BEARER_TOKEN", "").strip()
X_CENTS_PER_DAY = 300
WELCOMES_PER_DAY = 20

# Goes to `docker compose logs`. Django by itself only mails a crash to the admins in production, and we have none set.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"line": {"format": "{asctime} {levelname} {name}: {message}", "style": "{"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "line"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
    "loggers": {
        "django": {"handlers": ["console"], "level": "INFO", "propagate": False},
        # Crashes, but not every page a bot asks for that doesn't exist.
        "django.request": {"level": "ERROR"},
        # On INFO they write down whole addresses, and Reoon's has the key in it.
        "httpx": {"level": "WARNING"},
        "httpcore": {"level": "WARNING"},
    },
}
