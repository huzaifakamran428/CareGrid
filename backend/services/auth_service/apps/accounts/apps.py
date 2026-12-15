from django.apps import AppConfig


class CareGridAppConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "services.auth_service.apps.accounts"
    label = "auth_accounts"

    def ready(self):
        from . import schema