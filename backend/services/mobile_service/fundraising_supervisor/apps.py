from django.apps import AppConfig


class FundraisingSupervisorConfig(AppConfig):
    name = "fundraising_supervisor"
    verbose_name = "Fundraising supervisor"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        from . import signals  # noqa: F401
