import os
import sys
from pathlib import Path

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'services.subscription_service.config.settings.dev')
    if len(sys.argv) > 1 and sys.argv[1] in {'migrate', 'makemigrations', 'squashmigrations'}:
        raise SystemExit('Run core migrations through organization_service/manage.py only.')
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)
