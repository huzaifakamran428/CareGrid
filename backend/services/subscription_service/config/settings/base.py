from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[4]
for directory in (BACKEND_DIR, BACKEND_DIR / 'shared'):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))
from caregrid_common.django_settings import build_settings

APPLICATIONS = ['services.organization_service.apps.approvals.apps.CareGridAppConfig', 'services.organization_service.apps.labs.apps.CareGridAppConfig', 'services.organization_service.apps.ngos.apps.CareGridAppConfig', 'services.organization_service.apps.pharmacies.apps.CareGridAppConfig', 'services.organization_service.apps.restaurants.apps.CareGridAppConfig', 'services.organization_service.apps.sponsors.apps.CareGridAppConfig', 'services.beneficiary_service.apps.beneficiaries.apps.CareGridAppConfig', 'services.beneficiary_service.apps.prescriptions.apps.CareGridAppConfig', 'services.subscription_service.apps.licensing.apps.CareGridAppConfig']
DATABASE_KEY = 'CORE'
ROOT_URLCONF = 'services.subscription_service.config.urls'
WSGI_APPLICATION = 'services.subscription_service.config.wsgi.application'
ASGI_APPLICATION = 'services.subscription_service.config.asgi.application'
