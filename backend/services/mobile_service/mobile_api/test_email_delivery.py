from io import StringIO
from unittest.mock import patch
from email import policy
from email.parser import BytesParser
from email.utils import parseaddr
from smtplib import SMTPAuthenticationError

from django.core import mail
from django.core.management import call_command, CommandError
from django.test import SimpleTestCase, override_settings

from .email_delivery import EmailDeliveryError, send_verification_code


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    DEFAULT_FROM_EMAIL="CareGrid <sender@example.test>",
)
class VerificationEmailTests(SimpleTestCase):
    def test_render_both_formats_and_address_to_account(self):
        send_verification_code("recipient@example.test", "012345")
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ["recipient@example.test"])
        self.assertEqual(message.from_email, "CareGrid <sender@example.test>")
        self.assertIn("CareGrid", message.subject)
        self.assertNotIn("012345", message.subject)
        self.assertIn("012345", message.body)
        self.assertIn("5 minutes", message.body)
        self.assertEqual(message.alternatives[0].mimetype, "text/html")
        self.assertIn("012345", message.alternatives[0].content)
        self.assertIn("5 minutes", message.alternatives[0].content)
        self.assertIn("never share", message.body)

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
        call_command("test_smtp", "recipient@example.test", stdout=output)
        self.assertIn("SMTP accepted", output.getvalue())
        self.assertEqual(smtp.return_value.sendmail.call_args.args[1], ["recipient@example.test"])

    @patch("django.core.mail.backends.smtp.smtplib.SMTP")
    def test_diagnostic_does_not_leak_server_response(self, smtp):
        smtp.return_value.login.side_effect = SMTPAuthenticationError(535, b"private response")
        with self.assertRaises(CommandError) as error:
            call_command("test_smtp", "recipient@example.test")
        self.assertIn("SMTPAuthenticationError", str(error.exception))
        self.assertNotIn("private response", str(error.exception))
