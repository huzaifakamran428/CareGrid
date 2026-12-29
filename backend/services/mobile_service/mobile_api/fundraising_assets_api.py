"""Authenticated draft media operations; no publishing endpoint."""
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from .workflow_api import WorkflowAPI
from services.finance_service.apps.live_workflows.assets import create_assets, asset_summary


class CampaignAssetsAPI(WorkflowAPI):
    def post(self, request, campaign_id):
        ctx = self._context(request)
        if set(request.data) != {"request_key"}:
            raise ValidationError("Only request_key is accepted.")
        item = create_assets(ctx, campaign_id=campaign_id, request_key=request.data["request_key"])
        return Response(asset_summary(ctx, item.pk))

    def get(self, request, campaign_id):
        from rest_framework.exceptions import MethodNotAllowed
        raise MethodNotAllowed("GET")


class CampaignAssetAPI(WorkflowAPI):
    def get(self, request, asset_id):
        return Response(asset_summary(self._context(request), asset_id))

    def post(self, request, asset_id):
        from rest_framework.exceptions import MethodNotAllowed
        raise MethodNotAllowed("POST")
