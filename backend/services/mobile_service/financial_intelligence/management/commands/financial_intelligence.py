"""Read-only local/authorized operator status; no external calls."""
from django.core.management.base import BaseCommand, CommandError
from fundraising_supervisor.supervisor import require_portal
from fundraising_supervisor.models import AgentTenantConfig
from financial_intelligence.engine import forecast, serialize, current_month
from financial_intelligence.models import FinancialSnapshot
import json

class Command(BaseCommand):
    help = "Show financial intelligence status for an explicitly selected NGO."

    def add_arguments(self, parser):
        parser.add_argument("--ngo", required=True)

    def handle(self, *args, **opts):
        require_portal()
        try:
            config = AgentTenantConfig.objects.select_related("ngo").filter(ngo_id=opts["ngo"]).first()
        except (ValueError, TypeError):
            raise CommandError("Invalid NGO identifier.") from None
        if not config:
            raise CommandError("No configured NGO found.")
        latest = FinancialSnapshot.objects.filter(ngo=config.ngo, month=current_month()).order_by("-pk").first()
        self.stdout.write(json.dumps({"enabled": config.enabled, "latest": serialize(latest),
                                      "forecast": forecast(config.ngo)}, default=str, indent=2))
