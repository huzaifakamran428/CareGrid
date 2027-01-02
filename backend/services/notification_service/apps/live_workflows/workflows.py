from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from mobile_api.eligibility import LOCAL
from mobile_api.workflow_common import form, get, page, record
from .models import Notice


def load(ctx):
    items = Notice.objects.filter(recipient=ctx.user)
    if ctx.role == "ngo" and ctx.can_manage:
        items = items.filter(Q(listing=None) | Q(listing__ngo=ctx.ngo))
    else:
        items = items.filter(listing=None)
    records = []
    now = timezone.now()
    for item in items.select_related("listing").order_by("-created_at")[:100]:
        actions = [] if item.read else [form("read", "Mark as read")]
        details = {"Status": "Read" if item.read else "Unread",
                   "Date": item.created_at.astimezone(LOCAL).strftime("%d %b %Y %H:%M PKT")}
        row = record(item, item.text, details, actions)
        if item.listing_id and item.listing.expires_at > now and item.listing.status == "available":
            row["link"] = item.link
        elif item.workflow_link:
            row["link"] = item.workflow_link
            row["link_label"] = "View food record"
        records.append(row)
    return page("Notifications", [], records)


@transaction.atomic
def perform(ctx, action, pk, data, files):
    if action != "read":
        raise ValidationError("Unknown action.")
    obj = get(Notice.objects.filter(recipient=ctx.user), pk, True)
    obj.read = True
    obj.save(update_fields=["read"])
