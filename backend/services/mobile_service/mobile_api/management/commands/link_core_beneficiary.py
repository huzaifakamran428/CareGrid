from uuid import UUID
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction
from mobile_api import core
from mobile_api.models import CoreIdentityLink, MobileSession, EmailChallenge

class Command(BaseCommand):
    help = "Link a verified local login to its authoritative beneficiary identity UUID (development only)."

    def add_arguments(self, parser):
        parser.add_argument("user_id", type=int)
        parser.add_argument("identity_uuid", type=UUID)
        parser.add_argument("--verified-ownership", action="store_true", required=True)

    def handle(self, *args, **options):
        if not settings.DEBUG or not settings.CAREGRID_SHARED_CORE:
            raise CommandError("Only permitted in shared-core development mode.")
        identity = options["identity_uuid"]
        if not core.active_record(core.read_snapshot(identity)):
            raise CommandError("No eligible authoritative beneficiary for that identity.")
        try:
            with transaction.atomic():
                user = get_user_model().objects.select_for_update().get(pk=options["user_id"])
                if not user.is_active or user.is_staff or user.is_superuser or not user.email or not user.has_usable_password():
                    raise CommandError("An active non-staff verified login is required.")
                link, created = CoreIdentityLink.objects.get_or_create(user=user, defaults={"identity_uuid": identity})
                if link.identity_uuid != identity:
                    raise CommandError("Existing identity link differs; no changes made.")
                if created:
                    MobileSession.objects.filter(user=user).delete()
                    EmailChallenge.objects.filter(user=user, consumed=False).update(consumed=True)
        except (IntegrityError, get_user_model().DoesNotExist) as exc:
            raise CommandError("Account missing or identity already linked.") from exc
        self.stdout.write(self.style.SUCCESS("Verified identity linked; no core records modified."))
