from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[4]
for directory in (BACKEND_DIR, BACKEND_DIR / 'shared'):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))
from caregrid_common.django_settings import build_settings

APPLICATIONS = ['services.food_service.apps.ai_insights.apps.CareGridAppConfig', 'services.food_service.apps.collections.apps.CareGridAppConfig', 'services.food_service.apps.distributions.apps.CareGridAppConfig', 'services.food_service.apps.listings.apps.CareGridAppConfig', 'services.food_service.apps.locations.apps.CareGridAppConfig']
DATABASE_KEY = 'FOOD'
ROOT_URLCONF = 'services.food_service.config.urls'
WSGI_APPLICATION = 'services.food_service.config.wsgi.application'
ASGI_APPLICATION = 'services.food_service.config.asgi.application'
