from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[4]
for directory in (BACKEND_DIR, BACKEND_DIR / 'shared'):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))
from caregrid_common.django_settings import build_settings

APPLICATIONS = ['services.lab_service.apps.appointments.apps.CareGridAppConfig', 'services.lab_service.apps.lab_bills.apps.CareGridAppConfig', 'services.lab_service.apps.lab_tests.apps.CareGridAppConfig', 'services.lab_service.apps.reports.apps.CareGridAppConfig']
DATABASE_KEY = 'LAB'
ROOT_URLCONF = 'services.lab_service.config.urls'
WSGI_APPLICATION = 'services.lab_service.config.wsgi.application'
ASGI_APPLICATION = 'services.lab_service.config.asgi.application'
