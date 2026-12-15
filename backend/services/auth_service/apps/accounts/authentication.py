from uuid import UUID

from django.core import signing

from rest_framework.authentication import (
    BaseAuthentication,
    get_authorization_header,
)
from rest_framework.exceptions import AuthenticationFailed

from services.auth_service.apps.accounts.services.token_service import (
    get_valid_token,
)


class CareGridTokenAuthentication(BaseAuthentication):

    def authenticate(self, request):
        header = get_authorization_header(request).split()

        if not header:
            return None

        if len(header) != 2 or header[0].lower() != b"bearer":
            raise AuthenticationFailed("Invalid token header.")

        try:
            data = signing.loads(
                header[1].decode(),
                salt="caregrid-api",
                max_age=3600,
            )

            token_id = UUID(data["token"])

        except (
            signing.BadSignature,
            ValueError,
            TypeError,
            KeyError,
            UnicodeError,
        ):
            raise AuthenticationFailed(
                "Invalid or expired token."
            )

        token = get_valid_token(token_id)

        if token is None:
            raise AuthenticationFailed(
                "Invalid or expired token."
            )

        return token.user, token

    def authenticate_header(self, request):
        return "Bearer"