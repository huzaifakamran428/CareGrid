import json
import time
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, close_old_connections
from rest_framework.exceptions import APIException
from services.finance_service.apps.live_workflows.evaluation import worker_tick


class Command(BaseCommand):
    help = "Record daily scoped snapshots and review-only recommendations; no social writes."

    def add_arguments(self, parser):
        parser.add_argument("--actor-id", required=True)
        parser.add_argument("--ngo-id", required=True)
        parser.add_argument("--watch", action="store_true")
        parser.add_argument("--interval", type=int, default=3600)
        parser.add_argument("--limit", type=int, default=3)

    def handle(self, *args, **opts):
        if connection.vendor != "postgresql" or not 300 <= opts["interval"] <= 86400 or not 1 <= opts["limit"] <= 5:
            raise CommandError("Use portal PostgreSQL, interval 300–86400 and limit 1–5.")
        try:
            while True:
                close_old_connections()
                try:
                    result = worker_tick(opts["actor_id"], opts["ngo_id"], opts["limit"])
                except APIException as exc:
                    raise CommandError("Evaluation authorization or input check failed: " + type(exc).__name__) from None
                self.stdout.write(json.dumps(result))
                if not opts["watch"]:
                    return
                time.sleep(opts["interval"])
        except KeyboardInterrupt:
            self.stdout.write("Evaluation worker stopped.")
