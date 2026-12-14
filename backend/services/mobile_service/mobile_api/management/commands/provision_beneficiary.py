from getpass import getpass
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import transaction
from mobile_api.models import Beneficiary

class Command(BaseCommand):
    help = "Provision a beneficiary for local integration testing; no public self-registration."

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument("--name", required=True)
        parser.add_argument("--ngo-reference", required=True)
        parser.add_argument("--ngo-name", required=True)

    def handle(self, *args, **options):
        if not settings.DEBUG or settings.CAREGRID_SHARED_CORE:
            raise CommandError("Legacy SQLite demo only; use provision_core_login for shared mode.")
        email = options["email"].strip().lower()
        try:
            validate_email(email)
            if len(email) > 150:
                raise ValidationError("Email is too long")
            password = getpass("Beneficiary password: ")
            if password != getpass("Repeat password: "):
                raise ValidationError("Passwords differ")
            validate_password(password)
        except ValidationError as exc:
            raise CommandError(str(exc))
        with transaction.atomic():
            users = get_user_model().objects
            if users.filter(username__iexact=email).exists() or users.filter(email__iexact=email).exists():
                raise CommandError("Account already exists")
            user = users.create_user(username=email, email=email, password=password)
            Beneficiary.objects.create(user=user, full_name=options["name"],
                ngo_reference=options["ngo_reference"], ngo_name=options["ngo_name"], account_status="active")
        self.stdout.write(self.style.SUCCESS("Beneficiary provisioned. No digital ID issued."))
