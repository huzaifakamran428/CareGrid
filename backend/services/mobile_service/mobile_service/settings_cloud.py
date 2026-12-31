import os
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
# Isolated CareGrid cloud demo. Use fictional data only.
DEBUG = False
CAREGRID_PORTAL_POSTGRES = True
CAREGRID_SHARED_CORE = False
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    raise ImproperlyConfigured("Set DJANGO_SECRET_KEY")
_host = os.getenv("RENDER_EXTERNAL_HOSTNAME") or os.getenv("DJANGO_ALLOWED_HOSTS", "localhost")
ALLOWED_HOSTS = [_host]
CSRF_TRUSTED_ORIGINS = ["https://" + _host]
if os.getenv("RENDER") == "true":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
ROOT_URLCONF = "mobile_service.urls_cloud"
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
]
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates",
              "APP_DIRS": True, "OPTIONS": {"context_processors": [
                  "django.template.context_processors.request",
                  "django.contrib.auth.context_processors.auth",
                  "django.contrib.messages.context_processors.messages"]}}]

def required(name):
    value = os.getenv(name)
    if not value or value.startswith("replace-with-"):
        raise ImproperlyConfigured(f"Missing setting: {name}")
    return value

if required("DB_MOBILE_NAME") == os.getenv("DB_CORE_NAME", "caregrid_core_db"):
    raise ImproperlyConfigured("Use a separate portal database.")
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql",
    "NAME": required("DB_MOBILE_NAME"),
    "USER": required("DB_USER"),
    "PASSWORD": required("DB_PASSWORD"),
    "HOST": required("DB_HOST"),
    "PORT": required("DB_PORT"),
    "CONN_MAX_AGE": 0,
    "OPTIONS": {"sslmode": "require", "channel_binding": "require", "connect_timeout": 15},
}}
MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}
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
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = os.getenv("EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "1") == "1"
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "CareGrid <no-reply@caregrid.example>")
SECURE_SSL_REDIRECT = not DEBUG
SESSION_ENGINE = 'django.contrib.sessions.backends.db'
SESSION_COOKIE_NAME = 'caregrid_portal_session'
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
SESSION_COOKIE_AGE = 43200
CSRF_COOKIE_NAME = 'caregrid_portal_csrf'
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_HSTS_SECONDS = 3600
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["mobile_api.authentication.MobileAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.ScopedRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {"mobile_login": "10/min", "mobile_verify": "15/min", "mobile_signup": "5/hour"},
}


# Integrated demo only. Do not handle real records here.
CAREGRID_INTEGRATED_ADMIN = True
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
        "mobile_service.cloud_previews.CloudWorkspaceMiddleware",
    ]

# Limit multipart form shape; the reverse proxy must also enforce a total body limit.
DATA_UPLOAD_MAX_MEMORY_SIZE = 256 * 1024
DATA_UPLOAD_MAX_NUMBER_FILES = 4
FILE_UPLOAD_MAX_MEMORY_SIZE = 512 * 1024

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
