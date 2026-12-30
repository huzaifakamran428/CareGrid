from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email


class Command(BaseCommand):
    help = "Send a non-OTP test message to a mailbox you control using the configured SMTP backend."

    def add_arguments(self, parser):
        parser.add_argument("recipient")

    def handle(self, *args, **options):
        recipient = options["recipient"]
        try:
            validate_email(recipient)
        except ValidationError:
            raise CommandError("Enter one valid recipient email address.") from None
        if settings.EMAIL_BACKEND != "django.core.mail.backends.smtp.EmailBackend":
            raise CommandError("SMTP is not active. Set CAREGRID_CONSOLE_EMAIL=0 and configure SMTP.")
        try:
            sent = send_mail(
                "CareGrid | SMTP connection test",
                "Hello,\n\nCareGrid submitted this test message using its configured SMTP server. "
                "This message is not a sign-in code.\n\nThe CareGrid Team",
                None,
                [recipient],
                fail_silently=False,
            )
        except Exception as exc:
            # Avoid printing credentials, SMTP server responses or recipient data.
            raise CommandError(f"SMTP test failed ({type(exc).__name__}). Check the host, port, encryption, credentials and verified sender.") from None
        if sent != 1:
            raise CommandError("SMTP did not accept the test message.")
        self.stdout.write(self.style.SUCCESS("SMTP accepted the test message. Check the recipient's inbox and spam folder."))
