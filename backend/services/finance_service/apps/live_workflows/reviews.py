"""CAR-310 A4: immutable human review of the current asset and its exact hash."""
from django.db import transaction
from rest_framework.exceptions import ValidationError

from mobile_api.workflow_common import audit, get
from .assets import asset_hash, asset_input
from .fundraising import require_officer
from .models import CampaignApproval, CampaignAsset, FundraisingCampaign


def current_asset(ctx, ngo, asset_id):
    """Call inside an atomic transaction after obtaining the NGO scope lock."""
    asset = get(CampaignAsset.objects.filter(
        campaign__gap__need__ngo=ngo, campaign__gap__budget__ngo=ngo), asset_id)
    campaign = get(FundraisingCampaign.objects.filter(
        gap__need__ngo=ngo, gap__budget__ngo=ngo), asset.campaign_id, lock=True)
    asset = get(CampaignAsset.objects.filter(campaign=campaign), asset_id, lock=True)
    latest = CampaignAsset.objects.filter(campaign=campaign).order_by("-version").first()
    if latest.pk != asset.pk:
        raise ValidationError("Asset has been superseded; review the newest version.")
    source, payload = asset_input(ctx, campaign, ngo)
    if (asset.source_digest != source or asset.payload != payload
            or asset.content_digest != asset_hash(campaign.pk, asset.version, source, payload)):
        raise ValidationError("Asset is stale or failed integrity verification.")
    return asset


def approved_asset(ctx, ngo, approval):
    if approval.decision != CampaignApproval.Decision.APPROVED:
        raise ValidationError("Human approval is required.")
    asset = current_asset(ctx, ngo, approval.asset_id)
    if approval.content_digest != asset.content_digest:
        raise ValidationError("Approval does not match the current content hash.")
    return asset


def scoped_reviews(ngo):
    return CampaignApproval.objects.filter(
        asset__campaign__gap__need__ngo=ngo, asset__campaign__gap__budget__ngo=ngo)


@transaction.atomic
def review(ctx, *, asset_id, expected_digest, decision, reason=""):
    ngo = require_officer(ctx)
    if not isinstance(decision, str) or decision not in ("approved", "rejected"):
        raise ValidationError("Choose approved or rejected.")
    if not isinstance(reason, str) or len(reason.strip()) > 500:
        raise ValidationError("Review reason is invalid.")
    reason = reason.strip()
    if decision == "rejected" and not reason:
        raise ValidationError("A rejection reason is required.")
    asset = current_asset(ctx, ngo, asset_id)
    if not isinstance(expected_digest, str) or expected_digest != asset.content_digest:
        raise ValidationError("Review the exact content version before deciding.")
    existing = CampaignApproval.objects.filter(asset=asset).first()
    if existing:
        if (existing.content_digest == expected_digest and existing.decision == decision
                and existing.reason == reason and existing.reviewed_by_id == ctx.user.pk):
            return existing
        raise ValidationError("Decision is immutable; generate a new version for reapproval.")
    item = CampaignApproval.objects.create(asset=asset, content_digest=expected_digest,
        decision=decision, reason=reason, reviewed_by=ctx.user)
    audit(ctx, "fundraising.review." + decision, item)
    return item


@transaction.atomic
def review_summary(ctx, asset_id):
    ngo = require_officer(ctx)
    asset = get(CampaignAsset.objects.filter(
        campaign__gap__need__ngo=ngo, campaign__gap__budget__ngo=ngo), asset_id)
    row = CampaignApproval.objects.filter(asset=asset).first()
    current = False
    try:
        current_asset(ctx, ngo, asset.pk)
        current = True
    except ValidationError:
        pass
    valid = bool(row and current and row.decision == "approved" and row.content_digest == asset.content_digest)
    return {"asset_id": asset.pk, "version": asset.version, "content_digest": asset.content_digest,
            "approval_id": row.pk if row else None, "decision": row.decision if row else "pending",
            "reason": row.reason if row else "", "reviewed_at": row.reviewed_at if row else None,
            "current": current, "approved_for_sandbox_scheduling": valid, "live_publication_authorized": False}


@transaction.atomic
def manual_export(ctx, approval_id):
    ngo = require_officer(ctx)
    approval = get(scoped_reviews(ngo), approval_id)
    asset = approved_asset(ctx, ngo, approval)
    return {"mode": "manual_export", "live_publication_authorized": False,
            "approval_id": approval.pk, "asset_id": asset.pk, "version": asset.version,
            "content_digest": asset.content_digest, "payload": asset.payload,
            "notice": "Approved content export only; no external account or post is created."}
