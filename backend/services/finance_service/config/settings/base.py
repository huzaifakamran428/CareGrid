from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[4]
for directory in (BACKEND_DIR, BACKEND_DIR / 'shared'):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))
from caregrid_common.django_settings import build_settings

APPLICATIONS = ['services.finance_service.apps.donations.apps.CareGridAppConfig', 'services.finance_service.apps.payments.apps.CareGridAppConfig', 'services.finance_service.apps.settlements.apps.CareGridAppConfig', 'services.finance_service.apps.sponsor_portal.apps.CareGridAppConfig', 'services.finance_service.apps.subsidy_rules.apps.CareGridAppConfig']
DATABASE_KEY = 'FINANCE'
ROOT_URLCONF = 'services.finance_service.config.urls'
WSGI_APPLICATION = 'services.finance_service.config.wsgi.application'
ASGI_APPLICATION = 'services.finance_service.config.asgi.application'
