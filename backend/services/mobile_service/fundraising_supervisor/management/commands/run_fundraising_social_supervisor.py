"""Autonomous, opted-in, multi-NGO social work; no autonomous approval."""
import json
import time
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections, OperationalError
from rest_framework.exceptions import APIException
from ai_services.fundraising_service.social_connector import SocialConfigError, SocialRemoteError
from services.finance_service.apps.live_workflows import social, evaluation, social_accounts
from ...models import AgentTenantConfig
from ...supervisor import require_portal


class Command(BaseCommand):
    help = "Process approved social posts, inbound questions and measured campaign snapshots for enabled NGOs."

    def add_arguments(self, parser):
        parser.add_argument("--watch", action="store_true")
        parser.add_argument("--poll", type=int, default=60)
        parser.add_argument("--limit", type=int, default=5)
        parser.add_argument("--check", action="store_true")

    def handle(self, *args, **opts):
        if not 15 <= opts["poll"] <= 3600 or not 1 <= opts["limit"] <= 20:
            raise CommandError("Use --poll 15–3600 and --limit 1–20.")
        try:
            require_portal()
        except APIException:
            raise CommandError("Integrated PostgreSQL portal required.") from None
        if opts["check"]:
            self.stdout.write("Social automation preflight passed; no remote calls.")
            return
        self.stdout.write("Social worker started. Only explicit approvals can publish.")
        # Rotate across enabled organizations; never depend on a single hard-coded actor.
        cursor = 0
        try:
            while True:
                close_old_connections()
                try:
                    social_accounts.cleanup()
                    configs = AgentTenantConfig.objects.filter(enabled=True)
                    rows = list(configs.filter(pk__gt=cursor).order_by("pk").values_list(
                        "pk", "ngo_id", "actor_id")[:50])
                    if not rows:
                        cursor = 0
                        rows = list(configs.order_by("pk").values_list("pk", "ngo_id", "actor_id")[:50])
                    for pk, ngo, actor in rows:
                        cursor = pk
                        for label, handler in (
                            ("social", lambda: social.worker_tick(actor, ngo, opts["limit"], require_enabled=True)),
                            ("evaluation", lambda: evaluation.worker_tick(actor, ngo, opts["limit"])
                             if social.enabled(actor, ngo) else []),
                        ):
                            try:
                                result = handler()
                                if result:
                                    self.stdout.write(json.dumps({"ngo": str(ngo), "lane": label, "result": result}, default=str))
                            except (APIException, SocialConfigError, SocialRemoteError, OSError, ValueError) as exc:
                                self.stderr.write(f"NGO {ngo}: {label} paused ({type(exc).__name__}).")
                            close_old_connections()
                except OperationalError:
                    self.stderr.write("Database temporarily unavailable; backoff without replaying remote writes.")
                    close_old_connections()
                    if not opts["watch"]:
                        raise CommandError("Database unavailable.") from None
                    time.sleep(30)
                    continue
                if not opts["watch"]:
                    return
                time.sleep(opts["poll"])
        except KeyboardInterrupt:
            self.stdout.write("Social supervisor stopped.")
