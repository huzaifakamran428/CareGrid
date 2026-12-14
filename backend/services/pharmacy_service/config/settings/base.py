from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[4]
for directory in (BACKEND_DIR, BACKEND_DIR / 'shared'):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))
from caregrid_common.django_settings import build_settings

APPLICATIONS = ['services.pharmacy_service.apps.eligibility.apps.CareGridAppConfig', 'services.pharmacy_service.apps.medicine_transactions.apps.CareGridAppConfig', 'services.pharmacy_service.apps.subsidy.apps.CareGridAppConfig']
DATABASE_KEY = 'PHARMACY'
ROOT_URLCONF = 'services.pharmacy_service.config.urls'
WSGI_APPLICATION = 'services.pharmacy_service.config.wsgi.application'
ASGI_APPLICATION = 'services.pharmacy_service.config.asgi.application'
