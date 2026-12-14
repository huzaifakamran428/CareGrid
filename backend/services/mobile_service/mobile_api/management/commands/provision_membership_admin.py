from getpass import getpass
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

class Command(BaseCommand):
    help="Provision a Membership Administrator from a trusted terminal (no public staff signup)."
    def add_arguments(self,parser):
        parser.add_argument("email")
    def handle(self,*args,**options):
        if not settings.DEBUG or settings.CAREGRID_SHARED_CORE:
            raise CommandError("Legacy SQLite demo only; central staff accounts require the auth service.")
        email=options["email"].strip().lower()
        try:
            validate_email(email)
            if len(email)>150: raise ValidationError("Email too long")
            candidate=get_user_model()(username=email,email=email)
            password=getpass("Password: ")
            if password!=getpass("Repeat password: "): raise ValidationError("Passwords differ")
            validate_password(password,candidate)
        except ValidationError as exc:
            raise CommandError(str(exc))
        with transaction.atomic():
            if get_user_model().objects.filter(email__iexact=email).exists() or get_user_model().objects.filter(username__iexact=email).exists():
                raise CommandError("Account already exists.")
            user=get_user_model().objects.create_user(username=email,email=email,password=password,is_staff=True)
            user.groups.add(Group.objects.get_or_create(name="CareGrid Membership Admin")[0])
        self.stdout.write(self.style.SUCCESS("Membership Administrator provisioned."))
