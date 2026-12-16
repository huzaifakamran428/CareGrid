"""Foreign keys shared by the integrated portal's live workflow models."""

from django.conf import settings
from django.db import models


def user_field(related_name="+"):
    return models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name=related_name
    )


def tenant_field():
    return models.ForeignKey(
        "mobile_api.RegistrationApplication", on_delete=models.PROTECT, related_name="+"
    )
