import os
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
DEBUG = os.getenv("CAREGRID_LOCAL_DEV") == "1"
CAREGRID_PRIVATE_PILOT = os.getenv("CAREGRID_PRIVATE_PILOT") == "1"
if CAREGRID_PRIVATE_PILOT and (DEBUG or os.getenv("CAREGRID_PORTAL_POSTGRES") != "1"
        or os.getenv("CAREGRID_INTEGRATED_ADMIN") != "1"
        or os.getenv("CAREGRID_SQLITE") == "1"):
    raise ImproperlyConfigured("Private pilot requires DEBUG off and explicit integrated PostgreSQL.")
if DEBUG:
    from dotenv import load_dotenv
    load_dotenv(BASE_DIR.parents[1] / ".env", override=False)
CAREGRID_PORTAL_POSTGRES = (DEBUG or CAREGRID_PRIVATE_PILOT) and os.getenv("CAREGRID_PORTAL_POSTGRES") == "1"
CAREGRID_SHARED_CORE = not (CAREGRID_PORTAL_POSTGRES or (DEBUG and os.getenv("CAREGRID_SQLITE") == "1"))
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    raise ImproperlyConfigured("Set DJANGO_SECRET_KEY")
ALLOWED_HOSTS = os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
if CAREGRID_PRIVATE_PILOT:
    token = os.getenv("CAREGRID_FUNDRAISING_TOKEN", "")
    if (len(token) < 32 or token.startswith("replace-with-")
            or len(SECRET_KEY) < 50 or SECRET_KEY.startswith("replace-with-")
            or set(ALLOWED_HOSTS) - {"localhost", "127.0.0.1"}
            or os.getenv("CAREGRID_SOCIAL_LIVE", "0") != "0"
            or os.getenv("CAREGRID_SOCIAL_ENGAGEMENT_LIVE", "0") != "0"
            or os.getenv("CAREGRID_SOCIAL_INSIGHTS_LIVE", "0") != "0"
            or os.getenv("CAREGRID_FUNDRAISING_PROVIDER", "mock") != "mock"):
        raise ImproperlyConfigured("Private pilot requires a strong secret, loopback hosts and sandbox providers.")
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    CSRF_TRUSTED_ORIGINS = ["https://localhost:8443", "https://127.0.0.1:8443"]
ROOT_URLCONF = "mobile_service.urls"
INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "rest_framework", "mobile_api",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "mobile_api.middleware.NoStoreMobileResponses",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "mobile_api.middleware.SecuritySessionMiddleware",
]
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates",
              "APP_DIRS": True, "OPTIONS": {"context_processors": [
                  "django.template.context_processors.request",
                  "django.contrib.auth.context_processors.auth",
                  "django.contrib.messages.context_processors.messages"]}}]
if not CAREGRID_SHARED_CORE and not CAREGRID_PORTAL_POSTGRES:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3",
                             "NAME": BASE_DIR / "mobile.sqlite3"}}
else:
    def db_required(key):
        value = os.getenv(key)
        if not value or value.startswith("replace-with-"):
            raise ImproperlyConfigured(f"Missing or placeholder setting: {key}")
        return value

    def pg(name, user, password):
        return {"ENGINE": "django.db.backends.postgresql", "NAME": name,
                "USER": user, "PASSWORD": password, "HOST": db_required("DB_HOST"),
                "PORT": db_required("DB_PORT"), "CONN_MAX_AGE": 0}

    DATABASES = {"default": pg(db_required("DB_MOBILE_NAME"), db_required("DB_USER"), db_required("DB_PASSWORD"))}
    if DATABASES["default"]["NAME"] == db_required("DB_CORE_NAME"):
        raise ImproperlyConfigured("Mobile and core databases must be distinct.")
    if CAREGRID_SHARED_CORE:
        DATABASES["core"] = pg(db_required("DB_CORE_NAME"), db_required("DB_CORE_READ_USER"), db_required("DB_CORE_READ_PASSWORD"))
        DATABASES["core"]["OPTIONS"] = {"options": "-c default_transaction_read_only=on -c statement_timeout=5000"}
        DATABASE_ROUTERS = ["mobile_api.core.CoreReadOnlyRouter"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
TIME_ZONE = "UTC"
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
     "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
EMAIL_BACKEND = ("django.core.mail.backends.console.EmailBackend" if (DEBUG or CAREGRID_PRIVATE_PILOT) and
    os.getenv("CAREGRID_CONSOLE_EMAIL") == "1" else "django.core.mail.backends.smtp.EmailBackend")
# SMTP credentials come from the server environment (backend/.env in local
# development). Never send them to Flutter, browser code or source control.
EMAIL_HOST = os.getenv("EMAIL_HOST", "localhost").strip()
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "").strip()
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_SSL = os.getenv("EMAIL_USE_SSL", "0") == "1"
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "0" if EMAIL_USE_SSL else "1") == "1"
if EMAIL_USE_TLS and EMAIL_USE_SSL:
    raise ImproperlyConfigured("Enable either EMAIL_USE_TLS or EMAIL_USE_SSL, not both.")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "465" if EMAIL_USE_SSL else "587"))
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = os.getenv(
    "DEFAULT_FROM_EMAIL", f"CareGrid <{EMAIL_HOST_USER or 'no-reply@caregrid.example'}>"
)
SECURE_SSL_REDIRECT = not DEBUG
SESSION_ENGINE = 'django.contrib.sessions.backends.db'
SESSION_COOKIE_NAME = 'caregrid_portal_session'
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
SESSION_COOKIE_AGE = 43200
CSRF_COOKIE_NAME = 'caregrid_portal_csrf'
CSRF_FAILURE_VIEW = 'mobile_api.password_recovery.security_csrf_failure'
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_HSTS_SECONDS = 0 if DEBUG else 31536000
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["mobile_api.authentication.MobileAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.ScopedRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {"mobile_login": "10/min", "mobile_verify": "15/min", "mobile_signup": "5/hour"},
}


# Local integration uses the existing CareGrid System Admin UI with the same
# database and actual Django administrator credentials as the mobile APIs.
# Private pilot is loopback-only, sandbox-only and not a production public portal.
CAREGRID_INTEGRATED_ADMIN = not CAREGRID_SHARED_CORE and (DEBUG or CAREGRID_PRIVATE_PILOT) and os.getenv("CAREGRID_INTEGRATED_ADMIN", "1") == "1"
if CAREGRID_INTEGRATED_ADMIN:
    import sys
    PORTAL_ROOT = BASE_DIR.parents[2] / "frontend" / "web" / "django_portal"
    sys.path.insert(0, str(PORTAL_ROOT))
    INSTALLED_APPS += ["modules.auth_module", "modules.admin_module"]
    TEMPLATES[0]["DIRS"] = [PORTAL_ROOT / "templates"]
    TEMPLATES[0]["OPTIONS"]["context_processors"].append("mobile_api.studio.navigation")
    STATICFILES_DIRS = [PORTAL_ROOT / "static"]
    MIDDLEWARE += [
        "django.middleware.clickjacking.XFrameOptionsMiddleware",
        "mobile_api.portal.AdminWorkspaceMiddleware",
    ]

# Limit multipart form shape; the reverse proxy must also enforce a total body limit.
DATA_UPLOAD_MAX_MEMORY_SIZE = 256 * 1024
DATA_UPLOAD_MAX_NUMBER_FILES = 4
FILE_UPLOAD_MAX_MEMORY_SIZE = 512 * 1024

# Explicit development-only CORS opt-in for Flutter Chrome.
if DEBUG and os.getenv('CAREGRID_LOCAL_CORS') == '1':
    INSTALLED_APPS += ['corsheaders']
    MIDDLEWARE.insert(1, 'corsheaders.middleware.CorsMiddleware')
    CORS_ALLOWED_ORIGIN_REGEXES = [r'^http://localhost:\d+$', r'^http://127\.0\.0\.1:\d+$']
    CORS_URLS_REGEX = r'^/api/mobile/v1/'

# Consolidated portal: domain code remains in its owning service package.
# Domain records share the portal database and its authenticated identity.
# Do not migrate them into the separate canonical core database.
import sys
sys.path.insert(0, str(BASE_DIR.parents[1]))
LIVE_WORKFLOW_APPS = [
    f"services.{service}_service.apps.live_workflows.apps.LiveWorkflowsConfig"
    for service in ("food", "lab", "pharmacy", "finance", "feedback", "notification", "admin")
]
INSTALLED_APPS += LIVE_WORKFLOW_APPS

# Fixed, trusted reset and OAuth callback origin; never derive sensitive links from Host.
CAREGRID_PUBLIC_ORIGIN = os.getenv("CAREGRID_PUBLIC_ORIGIN", "https://care-grid.duckdns.org").rstrip("/")
CAREGRID_GOOGLE_CLIENT_ID = os.getenv("CAREGRID_GOOGLE_CLIENT_ID", "").strip()
CAREGRID_GOOGLE_CLIENT_SECRET = os.getenv("CAREGRID_GOOGLE_CLIENT_SECRET", "")
PASSWORD_RESET_TIMEOUT = 1800
REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"].update({
    "email_proof": "10/hour", "email_proof_verify": "30/hour", "password_recovery": "5/hour",
    "google_start": "10/hour", "google_poll": "60/min",
})


# BEGIN CAR-310 autonomous supervisor phase 1
INSTALLED_APPS += ["fundraising_supervisor.apps.FundraisingSupervisorConfig"]
# END CAR-310 autonomous supervisor phase 1

# CAR-310 financial intelligence phase 2
INSTALLED_APPS += ["financial_intelligence.apps.FinancialIntelligenceConfig"]
