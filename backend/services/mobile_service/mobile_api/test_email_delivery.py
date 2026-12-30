from io import StringIO
from unittest.mock import patch
from email import policy
from email.parser import BytesParser
from email.utils import parseaddr
from smtplib import SMTPAuthenticationError

from django.core import mail
from django.core.management import call_command, CommandError
from django.test import SimpleTestCase, TestCase, override_settings
from django.contrib.auth import get_user_model

from .email_delivery import EmailDeliveryError, account_greeting_name, send_verification_code
from .models import Beneficiary, RegistrationApplication


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    DEFAULT_FROM_EMAIL="CareGrid <sender@example.test>",
)
class VerificationEmailTests(SimpleTestCase):
    def test_render_both_formats_and_address_to_account(self):
        send_verification_code("recipient@example.test", "012345", "Huzaifa Kamran")
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ["recipient@example.test"])
        self.assertEqual(message.from_email, "CareGrid <sender@example.test>")
        self.assertIn("CareGrid", message.subject)
        self.assertNotIn("012345", message.subject)
        self.assertIn("012345", message.body)
        self.assertIn("Hello Huzaifa Kamran,", message.body)
        self.assertIn("Hello Huzaifa Kamran,", message.alternatives[0].content)
        self.assertIn("cid:caregrid-email-logo", message.alternatives[0].content)
        self.assertEqual(message.attachments[0]["Content-ID"], "<caregrid-email-logo>")
        self.assertEqual(message.attachments[0].get_content_type(), "image/jpeg")
        self.assertIn("5 minutes", message.body)
        self.assertEqual(message.alternatives[0].mimetype, "text/html")
        self.assertIn("012345", message.alternatives[0].content)
        self.assertIn("5 minutes", message.alternatives[0].content)
        self.assertIn("never share", message.body)

    def test_greeting_handles_missing_name_and_escapes_html(self):
        send_verification_code("recipient@example.test", "123456", "   ")
        self.assertIn("Hello,", mail.outbox[-1].body)
        self.assertNotIn("recipient@example.test", mail.outbox[-1].body)

        send_verification_code("recipient@example.test", "123456", "<Example & Co>")
        message = mail.outbox[-1]
        self.assertIn("Hello <Example & Co>,", message.body)
        self.assertIn("Hello &lt;Example &amp; Co&gt;,", message.alternatives[0].content)
        self.assertNotIn("Hello <Example & Co>,", message.alternatives[0].content)

    @patch("mobile_api.email_delivery.LOGO_PATH")
    def test_missing_logo_falls_back_to_text_brand(self, logo_path):
        logo_path.read_bytes.side_effect = FileNotFoundError()
        send_verification_code("recipient@example.test", "123456", "Huzaifa")
        self.assertFalse(mail.outbox[-1].attachments)
        self.assertNotIn("cid:caregrid-email-logo", mail.outbox[-1].alternatives[0].content)
        self.assertIn("Hello Huzaifa,", mail.outbox[-1].alternatives[0].content)

    @patch("mobile_api.email_delivery.EmailMultiAlternatives.send", return_value=0)
    def test_zero_delivery_fails(self, send):
        with self.assertRaises(EmailDeliveryError):
            send_verification_code("recipient@example.test", "123456")
        send.assert_called_once_with(fail_silently=False)

    def test_diagnostic_refuses_console_or_memory_backend(self):
        with self.assertRaisesMessage(CommandError, "SMTP is not active"):
            call_command("test_smtp", "recipient@example.test")


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
    EMAIL_HOST="smtp.example.test",
    EMAIL_PORT=587,
    EMAIL_HOST_USER="sender@example.test",
    EMAIL_HOST_PASSWORD="fictional-app-password",
    EMAIL_USE_TLS=True,
    EMAIL_USE_SSL=False,
    DEFAULT_FROM_EMAIL="CareGrid <sender@example.test>",
)
class SMTPTransportTests(SimpleTestCase):
    @patch("django.core.mail.backends.smtp.smtplib.SMTP")
    def test_smtp_uses_starttls_auth_and_recipient(self, smtp):
        connection = smtp.return_value
        connection.sendmail.return_value = {}
        send_verification_code("recipient@example.test", "123456")
        self.assertEqual(smtp.call_args.args[:2], ("smtp.example.test", 587))
        connection.starttls.assert_called_once()
        connection.login.assert_called_once_with("sender@example.test", "fictional-app-password")
        sender, recipients, content = connection.sendmail.call_args.args
        self.assertEqual(parseaddr(sender)[1], "sender@example.test")
        self.assertEqual(recipients, ["recipient@example.test"])
        message = BytesParser(policy=policy.default).parsebytes(content)
        self.assertIn("123456", message.get_body(("plain",)).get_content())
        self.assertIn("123456", message.get_body(("html",)).get_content())

    @patch("django.core.mail.backends.smtp.smtplib.SMTP")
    def test_diagnostic_reports_acceptance(self, smtp):
        smtp.return_value.sendmail.return_value = {}
        output = StringIO()
        call_command("test_smtp", "recipient@example.test", name="Huzaifa", stdout=output)
        self.assertIn("SMTP accepted", output.getvalue())
        self.assertEqual(smtp.return_value.sendmail.call_args.args[1], ["recipient@example.test"])
        message = BytesParser(policy=policy.default).parsebytes(smtp.return_value.sendmail.call_args.args[2])
        self.assertIn("preview (test only)", message["Subject"])
        for kind in ("plain", "html"):
            body = message.get_body((kind,)).get_content()
            self.assertIn("Hello Huzaifa,", body)
            self.assertIn("cannot be used to sign in", body)


    @patch("django.core.mail.backends.smtp.smtplib.SMTP")
    def test_diagnostic_does_not_leak_server_response(self, smtp):
        smtp.return_value.login.side_effect = SMTPAuthenticationError(535, b"private response")
        with self.assertRaises(CommandError) as error:
            call_command("test_smtp", "recipient@example.test")
        self.assertIn("SMTPAuthenticationError", str(error.exception))
        self.assertNotIn("private response", str(error.exception))


@override_settings(CAREGRID_SHARED_CORE=False)
class AccountGreetingTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="person@example.test", email="person@example.test", first_name="Account", last_name="Holder"
        )

    def test_account_name_fallback_for_admins(self):
        self.assertEqual(account_greeting_name(self.user), "Account Holder")
        self.user.first_name = self.user.last_name = ""
        self.assertEqual(account_greeting_name(self.user), "")

    def test_registration_name_and_beneficiary_profile_take_precedence(self):
        RegistrationApplication.objects.create(
            user=self.user, role="beneficiary", full_name="Registered Name",
            phone="00000000000", address="Fictional address",
        )
        self.assertEqual(account_greeting_name(self.user), "Registered Name")
        Beneficiary.objects.create(
            user=self.user, full_name="Updated Name", ngo_reference="TEST", ngo_name="Test NGO"
        )
        self.assertEqual(account_greeting_name(self.user), "Updated Name")

    @override_settings(CAREGRID_SHARED_CORE=True)
    @patch("mobile_api.core.linked_snapshot", return_value={"full_name": "Core Name"})
    def test_authoritative_core_name(self, snapshot):
        self.assertEqual(account_greeting_name(self.user), "Core Name")
        snapshot.assert_called_once_with(self.user)
