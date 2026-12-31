"""Shared server-side email delivery for the web and mobile login flows."""
from email.mime.image import MIMEImage
from pathlib import Path

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.core.validators import validate_email
from django.template.loader import render_to_string


class EmailDeliveryError(Exception):
    """The configured email backend did not accept the message."""


# Reuse the project's own logo rather than requiring internet image loading.
LOGO_PATH = (
    Path(__file__).resolve().parents[4]
    / "frontend/web/django_portal/static/img/caregrid_logo.jpg"
)
LOGO_CID = "caregrid-email-logo"


def account_greeting_name(user):
    """Use the authenticated account's stored name, never a request value."""
    from .models import Beneficiary, RegistrationApplication

    if settings.CAREGRID_SHARED_CORE:
        from . import core

        record = core.linked_snapshot(user)
        name = record.get("full_name") if record else None
    else:
        name = Beneficiary.objects.filter(user=user).values_list("full_name", flat=True).first()
        if not name:
            name = RegistrationApplication.objects.filter(user=user).values_list("full_name", flat=True).first()
    return name or user.get_full_name()


def build_verification_email(recipient, code, name=None, *, preview=False, ownership=False, security=False):
    validate_email(recipient)
    # Preserve the actual registered name (including multi-word names). Don't
    # guess a person's name from their email address or username.
    name = " ".join((name or "").split())[:200]
    # A missing logo should never prevent a security email from being delivered.
    try:
        logo = LOGO_PATH.read_bytes()
    except OSError:
        logo = None
    context = {
        "code": code,
        "name": name,
        "preview": preview,
        "ownership": ownership,
        "security": security,
        "minutes": 10 if ownership else 5,
        "logo_cid": LOGO_CID if logo else "",
    }
    message = EmailMultiAlternatives(
        subject=(
            "CareGrid | Verification email preview (test only)"
            if preview else "CareGrid | Verify your email address" if ownership else
            "CareGrid | Your security settings verification code" if security else "CareGrid | Your sign-in verification code"
        ),
        body=render_to_string("mobile_api/email/verification.txt", context).strip(),
        to=[recipient],
    )
    message.attach_alternative(
        render_to_string("mobile_api/email/verification.html", context), "text/html"
    )
    if logo:
        inline_logo = MIMEImage(logo, _subtype="jpeg")
        inline_logo.add_header("Content-ID", f"<{LOGO_CID}>")
        inline_logo.add_header("Content-Disposition", "inline", filename="caregrid-logo.jpg")
        message.mixed_subtype = "related"
        message.attach(inline_logo)
    return message


def send_verification_code(recipient, code, name=None, *, preview=False, ownership=False, security=False):
    message = build_verification_email(recipient, code, name, preview=preview, ownership=ownership, security=security)
    # Do not pretend delivery succeeded if a backend accepts zero messages.
    if message.send(fail_silently=False) != 1:
        raise EmailDeliveryError("Verification email was not accepted by the email backend.")
