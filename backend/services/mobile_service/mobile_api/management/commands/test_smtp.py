from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email

from ...email_delivery import send_verification_code


class Command(BaseCommand):
    help = "Send a branded verification email preview (not a valid OTP) to a mailbox you control."

    def add_arguments(self, parser):
        parser.add_argument("recipient")
        parser.add_argument("--name", default="", help="Greeting name for the preview email.")

    def handle(self, *args, **options):
        recipient = options["recipient"]
        try:
            validate_email(recipient)
        except ValidationError:
            raise CommandError("Enter one valid recipient email address.") from None
        if settings.EMAIL_BACKEND != "django.core.mail.backends.smtp.EmailBackend":
            raise CommandError("SMTP is not active. Set CAREGRID_CONSOLE_EMAIL=0 and configure SMTP.")
        try:
            send_verification_code(recipient, "123456", options["name"], preview=True)
        except Exception as exc:
            # Avoid printing credentials, SMTP server responses or recipient data.
            raise CommandError(f"SMTP test failed ({type(exc).__name__}). Check the host, port, encryption, credentials and verified sender.") from None
        self.stdout.write(self.style.SUCCESS("SMTP accepted the branded test email. Check the recipient's inbox and spam folder. The example code is not a valid login OTP."))
