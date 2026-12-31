from django.apps import AppConfig


class FinancialIntelligenceConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "financial_intelligence"

    def ready(self):
        from . import capture  # noqa: F401
