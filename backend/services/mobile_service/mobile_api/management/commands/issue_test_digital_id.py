from datetime import timedelta
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from mobile_api.models import Beneficiary

class Command(BaseCommand):
    help = "Issue a fictional test card locally; does not implement NGO registration."

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument("--digital-id", required=True)

    def handle(self, *args, **opts):
        if not settings.DEBUG or settings.CAREGRID_SHARED_CORE:
            raise CommandError("Local test mode only.")
        email = opts["email"].strip().lower()
        digital_id = opts["digital_id"].strip()
        if not email.endswith(".test") or not digital_id.startswith("CG-TEST-") or len(digital_id) > 80:
            raise CommandError("Use a fictional .test email and CG-TEST- ID.")
        with transaction.atomic():
            p = Beneficiary.objects.select_for_update().filter(user__email=email).first()
            if not p:
                raise CommandError("Test beneficiary not found.")
            if Beneficiary.objects.exclude(pk=p.pk).filter(digital_id=digital_id).exists():
                raise CommandError("ID already in use.")
            if p.digital_id:
                raise CommandError("A card has already been issued.")
            p.digital_id = digital_id
            p.card_status = "active"
            p.issued_at = timezone.localdate()
            p.expires_at = p.issued_at + timedelta(days=365)
            p.save()
        self.stdout.write(self.style.SUCCESS("Fictional test card issued."))
