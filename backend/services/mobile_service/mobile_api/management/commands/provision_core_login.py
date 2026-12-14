"""Create only a synthetic development login and verified UUID link; no core writes."""
from getpass import getpass
from uuid import UUID
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import transaction, IntegrityError
from mobile_api import core
from mobile_api.models import CoreIdentityLink

class Command(BaseCommand):
    help = "Create a fictional development login for an existing verified core identity."

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument("identity_uuid", type=UUID)
        parser.add_argument("--verified-ownership", action="store_true", required=True)

    def handle(self, *args, **options):
        if not settings.DEBUG or not settings.CAREGRID_SHARED_CORE:
            raise CommandError("Only permitted in shared-core development mode.")
        email = options["email"].strip().lower()
        identity = options["identity_uuid"]
        if not email.endswith(".test") or len(email) > 150:
            raise CommandError("Use a fictional .test email address and console OTP.")
        if not core.active_record(core.read_snapshot(identity)):
            raise CommandError("Core identity is not eligible.")
        users = get_user_model().objects
        try:
            validate_email(email)
            candidate = get_user_model()(username=email, email=email)
            password = getpass("Test account password: ")
            if password != getpass("Repeat password: "):
                raise ValidationError("Passwords differ.")
            validate_password(password, candidate)
            with transaction.atomic():
                if users.filter(username__iexact=email).exists() or users.filter(email__iexact=email).exists():
                    raise CommandError("Account exists. Use verified linking instead.")
                user = users.create_user(username=email, email=email, password=password)
                CoreIdentityLink.objects.create(user=user, identity_uuid=identity)
        except (ValidationError, IntegrityError) as exc:
            raise CommandError("Password invalid or identity already linked.") from exc
        self.stdout.write(self.style.SUCCESS("Synthetic login linked successfully. No core rows changed."))
