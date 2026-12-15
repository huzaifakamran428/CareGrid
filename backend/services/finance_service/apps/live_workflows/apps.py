from django.apps import AppConfig

class LiveWorkflowsConfig(AppConfig):
    name = 'services.finance_service.apps.live_workflows'
    label = 'finance_live'
    default_auto_field = 'django.db.models.BigAutoField'
