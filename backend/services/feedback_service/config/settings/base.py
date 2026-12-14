from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[4]
for directory in (BACKEND_DIR, BACKEND_DIR / 'shared'):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))
from caregrid_common.django_settings import build_settings

APPLICATIONS = ['services.feedback_service.apps.assistant.apps.CareGridAppConfig', 'services.feedback_service.apps.complaints.apps.CareGridAppConfig', 'services.feedback_service.apps.feedback.apps.CareGridAppConfig']
DATABASE_KEY = 'FEEDBACK'
ROOT_URLCONF = 'services.feedback_service.config.urls'
WSGI_APPLICATION = 'services.feedback_service.config.wsgi.application'
ASGI_APPLICATION = 'services.feedback_service.config.asgi.application'
