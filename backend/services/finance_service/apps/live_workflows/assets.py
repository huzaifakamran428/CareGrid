"""CAR-310 A3: verified, versioned, tenant-scoped draft campaign media."""
import hashlib
import json
import os
from decimal import Decimal

from django.db import transaction
from django.db.models import Max
from rest_framework.exceptions import ValidationError

from mobile_api.workflow_common import audit, get
from ai_services.fundraising_service.contracts import validate_content
from ai_services.fundraising_service.media import generate_assets, validate_destination

from .campaigns import parse_key
from .fundraising import funding_summary, require_officer
from .models import CampaignAsset, FundraisingCampaign


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def configured_destination(ngo):
    """Operations must independently verify destinations before configuring them."""
    try:
        mapping = json.loads(os.getenv("CAREGRID_VERIFIED_DONATION_URLS", "{}"))
        if not isinstance(mapping, dict):
            raise ValueError()
        return validate_destination(mapping.get(str(ngo.pk)))
    except (TypeError, ValueError):
        raise ValidationError("Verified donation destination configuration is invalid.")


def asset_input(ctx, campaign, ngo):
    summary = funding_summary(ctx, campaign.gap_id)
    facts = {k: summary[k] for k in ("currency", "month", "verified_requirement", "authorized_budget", "shortfall")}
    if (campaign.status != "draft" or not summary["campaign_recommended"]
            or campaign.facts != facts or campaign.target_amount != Decimal(facts["shortfall"])):
        raise ValidationError("Current, verified draft campaign required.")
    try:
        content = validate_content(campaign.content)
        destination = configured_destination(ngo)
        payload = generate_assets(campaign.target_amount, facts["currency"], destination)
    except (TypeError, ValueError, KeyError) as exc:
        raise ValidationError("Campaign media failed policy validation.") from exc
    source = digest({"campaign_id": campaign.pk, "facts": facts,
                     "content": content, "strategy": campaign.strategy,
                     "destination": destination})
    # Only fixed, factual and privacy-safe copy enters the media bundle.
    # A2 free-form draft remains on the campaign for separate human review.
    return source, payload


def asset_hash(campaign_id, version, source, payload):
    return digest({"campaign_id": campaign_id, "version": version,
                   "source_digest": source, "payload": payload})


@transaction.atomic
def create_assets(ctx, *, campaign_id, request_key):
    ngo = require_officer(ctx)
    key = parse_key(request_key)
    campaign = get(FundraisingCampaign.objects.filter(
        gap__need__ngo=ngo, gap__budget__ngo=ngo), campaign_id, lock=True)
    source, payload = asset_input(ctx, campaign, ngo)
    existing = CampaignAsset.objects.filter(campaign=campaign, request_key=key).first()
    if existing:
        if (existing.source_digest != source or existing.payload != payload
                or existing.content_digest != asset_hash(campaign.pk, existing.version, source, payload)):
            raise ValidationError("Request key already used for different or invalid content.")
        return existing
    version = (CampaignAsset.objects.filter(campaign=campaign).aggregate(
        largest=Max("version"))["largest"] or 0) + 1
    asset = CampaignAsset.objects.create(
        campaign=campaign, version=version, request_key=key, source_digest=source,
        content_digest=asset_hash(campaign.pk, version, source, payload),
        payload=payload, created_by=ctx.user,
    )
    audit(ctx, "fundraising.asset.generated", asset)
    return asset


@transaction.atomic
def asset_summary(ctx, asset_id):
    ngo = require_officer(ctx)
    asset = get(CampaignAsset.objects.filter(
        campaign__gap__need__ngo=ngo, campaign__gap__budget__ngo=ngo), asset_id)
    expected = asset_hash(asset.campaign_id, asset.version, asset.source_digest, asset.payload)
    if asset.content_digest != expected:
        raise ValidationError("Asset integrity check failed.")
    current = False
    try:
        source, payload = asset_input(ctx, asset.campaign, ngo)
        current = source == asset.source_digest and payload == asset.payload
    except ValidationError:
        pass
    return {"id": asset.pk, "campaign_id": asset.campaign_id, "version": asset.version,
            "content_digest": asset.content_digest, "current": current,
            "status": "draft", "publication_authorized": False, "payload": asset.payload}
