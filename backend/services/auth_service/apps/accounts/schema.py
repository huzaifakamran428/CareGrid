from drf_spectacular.extensions import (
    OpenApiAuthenticationExtension,
)


class CareGridAuthenticationScheme(OpenApiAuthenticationExtension):

    target_class = (
        "services.auth_service.apps.accounts."
        "authentication.CareGridTokenAuthentication"
    )

    name = "BearerAuth"

    def get_security_definition(self, auto_schema):
        return {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "SignedToken",
        }