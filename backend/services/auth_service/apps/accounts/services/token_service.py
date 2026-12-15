from datetime import timedelta

from django.core import signing
from django.utils import timezone

from services.auth_service.apps.accounts.models import LoginToken


TOKEN_EXPIRY = timedelta(hours=1)


def create_token(user):
    token = LoginToken.objects.create(user=user)

    return signing.dumps(
        {"token": str(token.id)},
        salt="caregrid-api",
    )


def get_valid_token(token_id):
    try:
        token = LoginToken.objects.select_related(
            "user"
        ).get(id=token_id)

    except (
        LoginToken.DoesNotExist,
        ValueError,
        TypeError,
    ):
        return None

    if not token.user.is_active:
        return None

    if timezone.now() >= token.created_at + TOKEN_EXPIRY:
        token.delete()
        return None

    return token


def revoke_token(token):
    token.delete()