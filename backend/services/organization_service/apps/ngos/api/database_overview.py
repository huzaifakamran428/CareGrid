from django.db import connections, DatabaseError
from django.contrib.auth import get_user_model
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema
from caregrid_common.sprint2_auth import require_role
from .sprint2 import NGO, Beneficiary, DigitalID, NGOSubscription, Sponsor, ServiceProvider, AuditLog, ActivityLog

@extend_schema(responses={200: {"type": "object", "additionalProperties": True}})
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def database_overview(request):
    require_role(request, "system_admin")
    modules = {
        "default": ("Core", [("NGOs", NGO), ("Beneficiaries", Beneficiary),
            ("Digital IDs", DigitalID), ("Subscriptions", NGOSubscription),
            ("Sponsors", Sponsor), ("Providers", ServiceProvider)]),
        "identity": ("Authentication", [("Users", get_user_model())]),
        "audit": ("Administration", [("Audit events", AuditLog), ("Activity events", ActivityLog)]),
    }
    result = []
    for alias, (label, models) in modules.items():
        connection = connections[alias]
        item = {"module": label, "database": connection.settings_dict["NAME"],
                "status": "available", "counts": {}}
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            for name, model in models:
                item["counts"][name] = model.objects.using(alias).count()
        except DatabaseError:
            item["status"] = "unavailable"
            item["counts"] = {}
        result.append(item)
    return Response({"databases": result})
