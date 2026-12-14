from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[4]
for directory in (BACKEND_DIR, BACKEND_DIR / 'shared'):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))
from caregrid_common.django_settings import build_settings

APPLICATIONS = ['services.auth_service.apps.accounts.apps.CareGridAppConfig', 'services.auth_service.apps.kyc.apps.CareGridAppConfig']
DATABASE_KEY = 'AUTH'
ROOT_URLCONF = 'services.auth_service.config.urls'
WSGI_APPLICATION = 'services.auth_service.config.wsgi.application'
ASGI_APPLICATION = 'services.auth_service.config.asgi.application'
