

from .base import *

globals().update(build_settings(DATABASE_KEY, APPLICATIONS, development=True, use_auth=False))

from caregrid_common.sprint2_settings import configure
configure(globals())
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
            ],
        },
    },
]

if "django.contrib.staticfiles" not in INSTALLED_APPS:
    INSTALLED_APPS += ["django.contrib.staticfiles"]

STATIC_URL = "/static/"
SPECTACULAR_SETTINGS = {
    **globals().get("SPECTACULAR_SETTINGS", {}),
    "COMPONENT_SPLIT_REQUEST": True,
}
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parents[2]

TEMPLATES[0]["DIRS"] = [
    SERVICE_DIR / "templates",
]

STATICFILES_DIRS = [
    SERVICE_DIR / "static",
]
SPECTACULAR_SETTINGS["TITLE"] = "CareGrid REST API"