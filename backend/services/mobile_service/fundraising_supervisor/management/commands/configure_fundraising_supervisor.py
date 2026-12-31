"""Trusted operator configuration. The existing NGO officer permissions remain mandatory."""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from rest_framework.exceptions import APIException

from mobile_api.models import NgoAdministrator
from services.finance_service.apps.live_workflows import agent
from ...models import AgentTenantConfig, AgentDecisionLog, AgentTask
from ...supervisor import require_portal, enable, disable


class Command(BaseCommand):
    help = "List, opt in, pause, or inspect the autonomous fundraising supervisor."

    def add_arguments(self, parser):
        mode = parser.add_mutually_exclusive_group(required=True)
        for flag in ("list", "enable", "enable-all", "disable", "status"):
            mode.add_argument("--" + flag, action="store_true")
        parser.add_argument("--ngo-id")
        parser.add_argument("--actor-id")
        parser.add_argument("--interval", type=int, default=300)
        parser.add_argument("--confirm-local-fictional", action="store_true")
        parser.add_argument("--recent", type=int, default=20)

    def handle(self, *args, **opts):
        try:
            require_portal()
            if opts["list"] or opts["enable_all"]:
                if opts["enable_all"]:
                    db = connection.settings_dict
                    if not (opts["confirm_local_fictional"] and settings.DEBUG and
                            db["HOST"] in ("127.0.0.1", "localhost", "::1")):
                        raise CommandError("Bulk opt-in is only for an explicitly confirmed fictional local dataset.")
                enabled = 0
                for link in NgoAdministrator.objects.select_related("ngo", "user").order_by("ngo_id"):
                    try:
                        ctx = agent.officer_context(link.user_id, link.ngo_id)
                        if not ctx.can_manage:
                            continue
                    except APIException:
                        continue
                    current = AgentTenantConfig.objects.filter(ngo_id=link.ngo_id).first()
                    self.stdout.write(f"NGO {link.ngo_id} | officer {link.user_id} | {link.ngo.full_name} | enabled={bool(current and current.enabled)}")
                    if opts["enable_all"]:
                        enable(link.ngo_id, link.user_id, opts["interval"])
                        enabled += 1
                if opts["enable_all"]:
                    self.stdout.write(self.style.SUCCESS(f"Enabled {enabled} authorized NGO(s)."))
                    if not enabled:
                        self.stdout.write("No active NGO administrators yet. Create/approve an NGO and assign its administrator, then repeat opt-in.")
                return
            if opts["enable"]:
                if not opts["ngo_id"] or not opts["actor_id"]:
                    raise CommandError("Use --ngo-id and --actor-id from --list.")
                config = enable(opts["ngo_id"], opts["actor_id"], opts["interval"])
                self.stdout.write(self.style.SUCCESS(f"Enabled NGO {config.ngo_id}."))
                return
            if opts["disable"]:
                if not opts["ngo_id"]:
                    raise CommandError("Use --ngo-id.")
                config = disable(opts["ngo_id"])
                self.stdout.write(self.style.SUCCESS(f"Paused NGO {config.ngo_id}; a tool already in-flight may need to finish."))
                return
            if not 1 <= opts["recent"] <= 100:
                raise CommandError("--recent must be 1–100.")
            configs = AgentTenantConfig.objects.order_by("pk")
            if opts["ngo_id"]:
                configs = configs.filter(ngo_id=opts["ngo_id"])
            for config in configs:
                self.stdout.write(f"NGO {config.ngo_id} | enabled={config.enabled} | officer={config.actor_id} | last={config.last_outcome or 'not scanned'} | next={config.next_scan_at.isoformat()}")
                for task in AgentTask.objects.filter(config=config).order_by("-pk")[:opts["recent"]]:
                    self.stdout.write(f"  task={task.pk} {task.state} {task.outcome} attempts={task.attempts} run={task.run_id}")
                for event in AgentDecisionLog.objects.filter(config=config).order_by("-created_at", "-pk")[:opts["recent"]]:
                    self.stdout.write(f"  {event.created_at.isoformat()} {event.code} task={event.task_id}")
        except APIException as exc:
            raise CommandError("Authorization or source validation failed: " + type(exc).__name__) from None
