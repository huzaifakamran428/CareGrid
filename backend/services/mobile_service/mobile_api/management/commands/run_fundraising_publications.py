"""Run due sandbox publishing jobs once, or watch a local queue."""
import time
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections
from services.finance_service.apps.live_workflows.publications import run_due


class Command(BaseCommand):
    help = "Process due CareGrid fundraising sandbox jobs; no live external posts."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=50)
        parser.add_argument("--watch", action="store_true")
        parser.add_argument("--interval", type=int, default=10)

    def handle(self, *args, **options):
        if not 1 <= options["limit"] <= 200 or not 1 <= options["interval"] <= 3600:
            raise CommandError("Invalid limit or interval.")
        try:
            while True:
                close_old_connections()
                results = run_due(options["limit"])
                self.stdout.write(f"SANDBOX ONLY: {len(results)} job(s) checked.")
                for pk, status in results:
                    self.stdout.write(f"Job {pk}: {status}")
                if not options["watch"]:
                    return
                time.sleep(options["interval"])
        except KeyboardInterrupt:
            self.stdout.write("Sandbox worker stopped.")
