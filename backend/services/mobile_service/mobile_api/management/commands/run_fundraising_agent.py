"""Opt-in worker for one configured NGO; never approves or publishes."""
import json
import time
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections, connection
from django.utils import timezone
from rest_framework.exceptions import APIException
from services.finance_service.apps.live_workflows.agent import tick, private_root, officer_context
from ai_services.fundraising_service.video import check_tools


class Command(BaseCommand):
    help = "Scan verified monthly funding and make an unapproved private video package."

    def add_arguments(self, parser):
        parser.add_argument("--actor-id", required=True)
        parser.add_argument("--ngo-id", required=True)
        parser.add_argument("--month", help="YYYY-MM-01; defaults to current month")
        parser.add_argument("--watch", action="store_true")
        parser.add_argument("--interval", type=int, default=300)
        parser.add_argument("--retry", action="store_true", help="Explicitly retry a failed checkpoint (maximum 3 total attempts)")

    def handle(self, *args, **opts):
        if connection.vendor != "postgresql":
            raise CommandError("Use the integrated PostgreSQL portal database.")
        if not 60 <= opts["interval"] <= 86400 or (opts["watch"] and opts["retry"]):
            raise CommandError("Use 60–86400 seconds; retries require a separate one-shot run.")
        try:
            officer_context(opts["actor_id"], opts["ngo_id"])
            private_root()
            check_tools()
            from langgraph.graph import StateGraph  # fail before creating a run if unavailable
        except Exception as exc:
            raise CommandError("Agent preflight failed: " + type(exc).__name__ + ". See FUNDRAISING_AGENT_VIDEO.md.") from None
        try:
            while True:
                close_old_connections()
                month = opts["month"] or timezone.localdate().replace(day=1).isoformat()
                try:
                    result = tick(opts["actor_id"], opts["ngo_id"], month, retry=opts["retry"])
                except APIException as exc:
                    raise CommandError("Agent scope or input check failed: " + type(exc).__name__) from None
                self.stdout.write(json.dumps(result))
                if result["stage"] == "failed":
                    self.stderr.write("Agent stopped safely; inspect dependencies and source state before a one-shot --retry.")
                    if not opts["watch"]:
                        raise CommandError("Agent run failed.")
                if not opts["watch"]:
                    return
                time.sleep(opts["interval"])
        except KeyboardInterrupt:
            self.stdout.write("Agent stopped.")
