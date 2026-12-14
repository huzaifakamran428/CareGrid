from pathlib import Path
import os
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2]

def required(name):
    value = os.getenv(name)
    if not value or value.startswith('replace-with-'):
        raise ImproperlyConfigured(f"Missing or placeholder setting: {name}")
    return value

def build_settings(database_key, applications, development=False, use_auth=False):
    if development:
        load_dotenv(BACKEND_DIR / '.env', override=False)
    installed = ['django.contrib.contenttypes']
    if use_auth:
        installed.append('django.contrib.auth')
    installed.extend(applications)
    return {
        'SECRET_KEY': required('DJANGO_SECRET_KEY'),
        'DEBUG': development,
        'ALLOWED_HOSTS': [h.strip() for h in required('DJANGO_ALLOWED_HOSTS').split(',') if h.strip()],
        'INSTALLED_APPS': installed,
        'MIDDLEWARE': ['django.middleware.security.SecurityMiddleware'],
        'DATABASES': {'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': required(f'DB_{database_key}_NAME'),
            'USER': required('DB_USER'),
            'PASSWORD': required('DB_PASSWORD'),
            'HOST': required('DB_HOST'),
            'PORT': required('DB_PORT'),
            'CONN_MAX_AGE': 0,
        }},
        'DEFAULT_AUTO_FIELD': 'django.db.models.BigAutoField',
        'USE_TZ': True,
        'TIME_ZONE': 'UTC',
        'LANGUAGE_CODE': 'en-us',
    }
