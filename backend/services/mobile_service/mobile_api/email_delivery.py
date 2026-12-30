"""Shared server-side email delivery for the web and mobile login flows."""
from django.core.mail import EmailMultiAlternatives
from django.core.validators import validate_email
from django.template.loader import render_to_string


class EmailDeliveryError(Exception):
    """The configured email backend did not accept the message."""


def send_verification_code(recipient, code):
    # Only the authenticated account's stored email is passed by login views.
    validate_email(recipient)
    context = {"code": code}
    message = EmailMultiAlternatives(
        subject="CareGrid | Your sign-in verification code",
        body=render_to_string("mobile_api/email/verification.txt", context).strip(),
        to=[recipient],
    )
    message.attach_alternative(
        render_to_string("mobile_api/email/verification.html", context), "text/html"
    )
    # Do not pretend delivery succeeded if a backend accepts zero messages.
    if message.send(fail_silently=False) != 1:
        raise EmailDeliveryError("Verification email was not accepted by the email backend.")
