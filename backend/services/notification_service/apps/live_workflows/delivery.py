"""The durable inbox also serves as a queue for optional push delivery."""
import logging
import os
from datetime import timedelta

import httpx
from django.db import transaction
from django.utils import timezone

from mobile_api.eligibility import LOCAL
from mobile_api.models import NgoAdministrator, RegistrationApplication
from services.food_service.apps.live_workflows.locations import areas_for_listing
from services.food_service.apps.live_workflows.stock import stock_snapshot
from .models import Notice

logger = logging.getLogger(__name__)


def audience(listing):
    if not areas_for_listing(listing):
        return None
    partner = RegistrationApplication.objects.filter(
        user=listing.restaurant, user__is_active=True, role="restaurant",
        status="approved", requested_ngo=listing.ngo).first()
    if not partner:
        return None
    recipient = NgoAdministrator.objects.filter(
        ngo=listing.ngo, user__is_active=True, ngo__user__is_active=True
    ).values_list("user_id", flat=True).first()
    return recipient, partner.full_name or listing.restaurant.get_username()


def enqueue(listing):
    target = audience(listing)
    if not target:
        return
    recipient, restaurant = target
    if recipient:
        deadline = listing.expires_at.astimezone(LOCAL).strftime("%d %b %Y %H:%M PKT")
        message = f"{restaurant[:65]} · {listing.title} · {listing.quantity} {listing.unit} · {deadline}"
        Notice.objects.get_or_create(recipient_id=recipient, listing=listing,
                                     defaults={"text": message, "push_due": timezone.now()})


def send(item):
    url = os.getenv("CAREGRID_PUSH_URL", "")
    token = os.getenv("CAREGRID_PUSH_TOKEN")
    if not url.startswith("https://") or not token:
        raise ValueError("Push gateway not configured")
    response = httpx.post(url, timeout=4, headers={
        "Authorization": f"Bearer {token}", "Idempotency-Key": f"listing-notice-{item.pk}",
    }, json={"recipient": item.recipient_id, "message": item.text, "link": item.link})
    response.raise_for_status()


@transaction.atomic
def deliver_one():
    item = Notice.objects.select_for_update(skip_locked=True).filter(
        push_due__lte=timezone.now(), pushed_at=None
    ).order_by("push_due", "pk").first()
    if not item:
        return False
    item.push_due = None
    listing = item.listing
    target = audience(listing)
    if target and target[0] == item.recipient_id and stock_snapshot(listing)["available"]:
        item.push_attempts += 1
        try:
            send(item)
        except (ValueError, httpx.HTTPError, httpx.InvalidURL) as exc:
            logger.warning("Push failed notice=%s attempt=%s error=%s",
                           item.pk, item.push_attempts, type(exc).__name__)
            if item.push_attempts < 6:
                item.push_due = timezone.now() + timedelta(seconds=5 * 2 ** (item.push_attempts - 1))
        else:
            item.pushed_at = timezone.now()
    item.save(update_fields=["push_due", "push_attempts", "pushed_at"])
    return True
