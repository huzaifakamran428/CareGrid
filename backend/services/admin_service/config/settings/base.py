from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[4]
for directory in (BACKEND_DIR, BACKEND_DIR / 'shared'):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))
from caregrid_common.django_settings import build_settings

APPLICATIONS = ['services.admin_service.apps.audit_logs.apps.CareGridAppConfig', 'services.admin_service.apps.dashboard.apps.CareGridAppConfig', 'services.admin_service.apps.monitoring.apps.CareGridAppConfig', 'services.admin_service.apps.reports.apps.CareGridAppConfig', 'services.admin_service.apps.user_management.apps.CareGridAppConfig']
DATABASE_KEY = 'ADMIN'
ROOT_URLCONF = 'services.admin_service.config.urls'
WSGI_APPLICATION = 'services.admin_service.config.wsgi.application'
ASGI_APPLICATION = 'services.admin_service.config.asgi.application'
