import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from services.notification_service.apps.live_workflows.delivery import deliver_one


class Command(BaseCommand):
    help = "Dispatch due listing notifications. Use --once to drain and exit."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true")

    def handle(self, *args, **options):
        while True:
            close_old_connections()
            if not deliver_one():
                if options["once"]:
                    return
                time.sleep(2)
