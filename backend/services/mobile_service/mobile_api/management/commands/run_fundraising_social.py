"""One scoped social outbox worker, opt-in live network calls only."""
import json
import time
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, close_old_connections
from rest_framework.exceptions import APIException
from services.finance_service.apps.live_workflows.social import worker_tick


class Command(BaseCommand):
    help = "Process approved video publications, inbound comments and queued replies for one authorized NGO."

    def add_arguments(self, parser):
        parser.add_argument("--actor-id", required=True)
        parser.add_argument("--ngo-id", required=True)
        parser.add_argument("--watch", action="store_true")
        parser.add_argument("--interval", type=int, default=300)
        parser.add_argument("--limit", type=int, default=5)

    def handle(self, *args, **opts):
        if connection.vendor != "postgresql":
            raise CommandError("Use integrated PostgreSQL portal mode.")
        if not 60 <= opts["interval"] <= 86400 or not 1 <= opts["limit"] <= 10:
            raise CommandError("Use interval 60–86400 seconds and limit 1–10.")
        try:
            while True:
                close_old_connections()
                try:
                    result = worker_tick(opts["actor_id"], opts["ngo_id"], opts["limit"])
                except APIException as exc:
                    raise CommandError("Social worker authorization or source check failed: " + type(exc).__name__) from None
                self.stdout.write(json.dumps(result))
                if not opts["watch"]:
                    return
                time.sleep(opts["interval"])
        except KeyboardInterrupt:
            self.stdout.write("Social worker stopped.")
