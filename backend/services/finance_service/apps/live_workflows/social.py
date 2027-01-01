"""Video-specific review, durable social outboxes and minimized inbound assistance."""
from datetime import timedelta, datetime, timezone as utc
import re
import os
from django.db import transaction
from django.core.cache import cache
from django.db.models import F, Q
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework.exceptions import APIException, ValidationError, PermissionDenied, NotFound
from mobile_api.workflow_common import audit, notice
from ai_services.fundraising_service.video import digest
from ai_services.fundraising_service import social_connector as meta
from .agent import officer_context, review_file
from . import social_accounts as accounts
from .assets import configured_destination
from .fundraising import require_officer
from .reviews import current_asset
from .publications import schedule_date
from .models import FundraisingAgentRun, VideoSocialPublication, SocialViewerExchange


def scoped(ngo):
    return VideoSocialPublication.objects.filter(run__gap__need__ngo=ngo, run__gap__budget__ngo=ngo)


def get_run(ngo, run_id):
    row = FundraisingAgentRun.objects.filter(pk=run_id, gap__need__ngo=ngo, gap__budget__ngo=ngo,
                                              stage="awaiting_review").first()
    if not row:
        raise NotFound("Current video draft not found.")
    return row


def get_pub(ngo, publication_id, lock=False):
    qs = scoped(ngo)
    if lock:
        qs = qs.select_for_update()
    row = qs.filter(pk=publication_id).first()
    if not row:
        raise NotFound("Video publication not found.")
    return row


def package(ctx, ngo, run_id, language, mode, when, *, open_file=False):
    if language not in ("en", "ur") or mode not in ("sandbox", "live"):
        raise ValidationError("Invalid language or mode.")
    run = get_run(ngo, run_id)
    if mode == "live":
        from financial_intelligence.engine import current_month
        if run.gap.need.month != current_month():
            raise ValidationError("The welfare month has changed; wait for the current funding scan.")
    try:
        binding = accounts.binding(ngo.pk, mode)
        page_id = binding["page_id"]
        if mode == "live":
            accounts.connector(ngo.pk, page_id, binding)  # credential required before review
            if run.manifest.get("presentation") != "publication_candidate_v1":
                raise ValidationError("Legacy watermarked draft cannot be published live; generate a new candidate.")
    except meta.SocialConfigError as exc:
        raise ValidationError(str(exc)) from None
    asset = current_asset(ctx, ngo, run.asset_id)
    destination = configured_destination(ngo)
    # The public caption is fixed verified copy, not free-form model output.
    amount = asset.campaign.target_amount
    caption = (f"Verified welfare funding shortfall: PKR {amount:,.2f}. Contact the NGO for verified details."
               if language == "en" else f"تصدیق شدہ فلاحی مالی کمی: PKR {amount:,.2f}۔ تصدیق شدہ تفصیلات کے لیے ادارے سے رابطہ کریں۔")
    if destination:
        caption += (" Official donation page: " if language == "en" else " عطیہ دینے کا تصدیق شدہ صفحہ: ") + destination
    if mode == "live" and not destination:
        raise ValidationError("Configure and independently verify the NGO donation destination before live review.")
    stream, _ = review_file(ctx, run.pk, language, "mp4")
    try:
        if not isinstance(run.manifest.get("manifest_digest"), str):
            raise ValidationError("Manifest missing.")
        value = {"run_id": run.pk, "asset_id": asset.pk, "manifest_digest": run.manifest["manifest_digest"],
                 "file_sha256": run.manifest["languages"][language]["files"][language + ".mp4"]["sha256"],
                 "language": language, "mode": mode, "platform": "facebook", "page_id": page_id,
                 "scheduled_for": when.isoformat(), "caption": caption, "destination": destination}
        value.update(binding)
        if open_file:
            return value, stream
        stream.close()
        return value
    except BaseException:
        stream.close()
        raise


@transaction.atomic
def preview(ctx, run_id, language, mode, scheduled_for):
    ngo = require_officer(ctx)
    when = schedule_date(scheduled_for)
    val = package(ctx, ngo, run_id, language, mode, when)
    return {**val, "package_digest": digest(val), "publication_authorized": False}


def automation_mode(ngo_id=None):
    mode = os.getenv("CAREGRID_AUTOMATION_MODE", "sandbox")
    if mode not in ("sandbox", "live"):
        raise ValidationError("Configure CAREGRID_AUTOMATION_MODE as sandbox or live.")
    selected = os.getenv("CAREGRID_LIVE_NGO_ID", "")
    return "sandbox" if mode == "live" and selected and ngo_id is not None and str(ngo_id) != selected else mode


@transaction.atomic
def recommended_preview(ctx, run_id):
    """Prepare an exact review, never an approval. Live mode fails closed."""
    ngo = require_officer(ctx)
    run = get_run(ngo, run_id)
    mode = automation_mode(ngo.pk)
    from financial_intelligence.engine import current_month
    if run.gap.need.month != current_month():
        raise ValidationError("This candidate is from an earlier welfare month.")
    preferred = os.getenv("CAREGRID_AUTOMATION_LANGUAGE", "en")
    if preferred not in ("en", "ur"):
        raise ValidationError("Configure CAREGRID_AUTOMATION_LANGUAGE as en or ur.")
    languages = run.manifest.get("languages", {})
    language = next((lang for lang in (preferred, "en", "ur") if lang in languages), None)
    if language is None:
        raise ValidationError("No complete video language is available.")
    if scoped(ngo).filter(run_id=run_id, mode=mode).exists():
        raise ValidationError("This candidate already has a decision in the configured mode.")
    if mode == "live" and os.getenv("CAREGRID_SOCIAL_LIVE") != "1":
        raise ValidationError("Live publishing is not enabled; ask the operator to configure it.")
    # Five minutes gives time to watch the candidate. The exact timestamp is
    # approved, and the existing worker picks up the due job without another action.
    when = (timezone.now() + timedelta(minutes=5)).replace(second=0, microsecond=0)
    return preview(ctx, run_id, language, mode, when.isoformat())


@transaction.atomic
def decide(ctx, *, run_id, language, mode, scheduled_for, expected_digest, decision, confirmed, reason=""):
    ngo = require_officer(ctx)
    if confirmed is not True or decision not in ("approved", "rejected"):
        raise ValidationError("Explicit video review decision required.")
    if not isinstance(reason, str) or len(reason) > 500 or (decision == "rejected" and not reason.strip()):
        raise ValidationError("Rejection reason required; maximum 500 characters.")
    when = schedule_date(scheduled_for)
    val = package(ctx, ngo, run_id, language, mode, when)
    if expected_digest != digest(val):
        raise ValidationError("Review package changed; reload the exact package.")
    existing = scoped(ngo).filter(run_id=run_id, language=language, mode=mode).first()
    if existing:
        if (existing.package_digest == expected_digest and existing.decision == decision
                and existing.approved_by_id == ctx.user.pk and existing.reason == reason.strip()):
            return existing
        raise ValidationError("Review is immutable; obtain a new verified candidate for a different decision.")
    now = timezone.now()
    if when > now + timedelta(days=30) or when < now - timedelta(minutes=5):
        raise ValidationError("Choose a schedule within the next 30 days.")
    row = VideoSocialPublication.objects.create(run_id=run_id, approved_by=ctx.user,
        language=language, mode=mode, page_id=val["page_id"], package=val, package_digest=expected_digest,
        decision=decision, reason=reason.strip(), scheduled_for=when, status="queued" if decision == "approved" else "rejected")
    audit(ctx, "fundraising.video." + decision, row)
    return row


@transaction.atomic
def cancel(ctx, publication_id):
    ngo = require_officer(ctx)
    row = get_pub(ngo, publication_id, lock=True)
    if row.status != "queued":
        raise ValidationError("Only a queued publication can be cancelled; in-flight/remote posts must be managed on the Page.")
    row.status = "cancelled"
    row.save(update_fields=["status", "updated_at"])
    audit(ctx, "fundraising.video.cancelled", row)
    return row


def publication_json(row):
    return {"id": row.pk, "run_id": row.run_id, "language": row.language, "mode": row.mode,
            "page_id": row.page_id, "decision": row.decision, "status": row.status,
            "package_digest": row.package_digest, "scheduled_for": row.scheduled_for, "receipt_id": row.receipt_id,
            "last_error": row.last_error, "live_publication_confirmed": row.mode == "live" and row.status == "published"}


@transaction.atomic
def list_publications(ctx):
    ngo = require_officer(ctx)
    return [publication_json(row) for row in scoped(ngo).order_by("-pk")[:100]]


def check_approved(ctx, ngo, row, *, open_file=False):
    if row.decision != "approved":
        raise ValidationError("Human-approved video required.")
    # Revalidate the actual approving officer, not merely the current operator.
    approver = officer_context(row.approved_by_id, ngo.pk)
    require_officer(approver)
    val = package(approver, ngo, row.run_id, row.language, row.mode, row.scheduled_for, open_file=open_file)
    stream = None
    if open_file:
        val, stream = val
    if val != row.package or digest(val) != row.package_digest or val["page_id"] != row.page_id:
        if stream:
            stream.close()
        raise ValidationError("Approval no longer matches the verified package.")
    return stream if open_file else val


@transaction.atomic
def claim_publication(actor_id, ngo_id, publication_id, require_enabled=False):
    ctx = officer_context(actor_id, ngo_id)
    ngo = require_officer(ctx)
    row = get_pub(ngo, publication_id, lock=True)
    if require_enabled and not enabled(actor_id, ngo_id):
        return None, "paused"
    if row.status != "queued" or row.scheduled_for > timezone.now():
        return None, row.status
    try:
        stream = check_approved(ctx, ngo, row, open_file=True)
    except (APIException, meta.SocialConfigError, OSError):
        row.status, row.last_error = "blocked", "approval_or_source_invalid"
        row.save(update_fields=["status", "last_error", "updated_at"])
        return None, row.status
    if row.mode == "sandbox":
        stream.close()
        row.status, row.receipt_id = "simulated", f"sandbox:facebook:{row.pk}"
        row.save(update_fields=["status", "receipt_id", "updated_at"])
        audit(ctx, "fundraising.video.simulated", row)
        return None, row.status
    row.status = "sending"
    row.save(update_fields=["status", "updated_at"])
    return (row.page_id, row.package["caption"], stream, row.package), row.status


@transaction.atomic
def finish_publication(publication_id, status, receipt="", error=""):
    row = VideoSocialPublication.objects.select_for_update().filter(pk=publication_id, status="sending").first()
    if row:
        row.status, row.receipt_id, row.last_error = status, receipt, error
        row.save(update_fields=["status", "receipt_id", "last_error", "updated_at"])
    return status


def dispatch_publication(actor_id, ngo_id, publication_id, require_enabled=False):
    request, stage = claim_publication(actor_id, ngo_id, publication_id, require_enabled)
    if not request:
        return stage
    page, caption, stream, package = request
    try:
        with stream:
            if require_enabled and not enabled(actor_id, ngo_id):
                return finish_publication(publication_id, "blocked", error="supervisor_paused")
            try:
                remote_connector = accounts.connector(ngo_id, page, package)
            except meta.SocialConfigError:
                return finish_publication(publication_id, "blocked", error="account_changed")
            remote = remote_connector.upload(stream, caption)
    except Exception:
        return finish_publication(publication_id, "uncertain", error="remote_write_not_confirmed")
    return finish_publication(publication_id, "submitted", remote)


def refresh_publication(actor_id, ngo_id, publication_id):
    with transaction.atomic():
        ctx = officer_context(actor_id, ngo_id)
        ngo = require_officer(ctx)
        row = get_pub(ngo, publication_id)
        if row.status != "submitted":
            return row.status
        # Confirm observed remote state even when a later financial gap changes.
        page, receipt, approved_package = row.page_id, row.receipt_id, row.package
    try:
        confirmed = accounts.connector(ngo_id, page).confirmed(receipt)
    except (meta.SocialConfigError, meta.SocialRemoteError):
        return "submitted"
    if confirmed:
        VideoSocialPublication.objects.filter(pk=publication_id, status="submitted", receipt_id=receipt).update(
            status="published", updated_at=timezone.now())
        return "published"
    return "submitted"


def check_live_observation(ngo, pub):
    """A historical confirmed publication remains observable after token renewal.

    This never authorizes a new upload. Require the same tenant, Page, immutable
    approved receipt and current connected credential before reading or ingesting.
    """
    if (pub.mode != "live" or pub.decision != "approved" or pub.status != "published"
            or not meta.numeric_id(pub.receipt_id) or not isinstance(pub.package, dict)
            or pub.package.get("page_id") != pub.page_id or pub.package.get("run_id") != pub.run_id
            or pub.package.get("mode") != "live" or digest(pub.package) != pub.package_digest):
        raise ValidationError("Confirmed approved live publication required.")
    return accounts.connector(ngo.pk, pub.page_id)


def live_reply_package(ctx, ngo, pub):
    """Authorize replies against current facts; only the credential revision may differ.

    A renewed token may retain the same Page without resurrecting any blocked or
    queued upload. Stale finance/content still blocks generated replies.
    """
    check_live_observation(ngo, pub)
    approver = officer_context(pub.approved_by_id, ngo.pk)
    require_officer(approver)
    val = package(approver, ngo, pub.run_id, pub.language, pub.mode, pub.scheduled_for)
    ignored = {"connection_id", "connection_revision"}
    if {k: v for k, v in val.items() if k not in ignored} != {k: v for k, v in pub.package.items() if k not in ignored}:
        raise ValidationError("Campaign facts or destination changed; staff assistance required.")
    return val


def exchange_status(row):
    return {"id": row.pk, "publication_id": row.publication_id, "mode": row.publication.mode, "channel": row.channel, "intent": row.intent,
            "language": row.language, "status": row.status, "reply": row.reply, "received_at": row.received_at,
            "receipt_id": row.receipt_id, "live_reply_confirmed": row.publication.mode == "live" and row.status == "sent"}


@transaction.atomic
def list_exchanges(ctx):
    ngo = require_officer(ctx)
    return [exchange_status(row) for row in SocialViewerExchange.objects.filter(
        publication__in=scoped(ngo)).select_related("publication").order_by("-pk")[:100]]


def prior_opt_out(pub, channel, viewer):
    return SocialViewerExchange.objects.filter(publication__page_id=pub.page_id, publication__mode=pub.mode,
        channel=channel, viewer_digest=viewer, status="opted_out").exists()


@transaction.atomic
def ingest(ctx, publication_id, channel, event_id, viewer_id, target, text, at):
    ngo = require_officer(ctx)
    pub = get_pub(ngo, publication_id, lock=True)
    expected = "simulated" if pub.mode == "sandbox" else "published"
    if pub.status != expected or channel not in ("comment", "messenger"):
        raise ValidationError("Only confirmed or simulated publications accept inbound events.")
    if not all(meta.safe_id(x) for x in (event_id, viewer_id, target)) or not isinstance(at, datetime) or timezone.is_naive(at):
        raise ValidationError("Invalid inbound event.")
    if pub.mode == "live" and not meta.engagement_enabled():
        raise ValidationError("Live replies disabled.")
    if pub.mode == "live":
        check_live_observation(ngo, pub)
        try:
            val = live_reply_package(ctx, ngo, pub)
        except (APIException, meta.SocialConfigError, OSError):
            # Preserve a minimized inbound event for staff even when campaign
            # facts/approval changed; never generate a reply to stale facts.
            val = None
    else:
        val = check_approved(ctx, ngo, pub)
    if at > timezone.now() + timedelta(minutes=5) or (pub.mode == "live" and at < pub.created_at):
        return None
    event = meta.fingerprint(pub.page_id, f"{channel}:event:{event_id}", pub.mode)
    viewer = meta.fingerprint(pub.page_id, f"{channel}:viewer:{viewer_id}", pub.mode)
    existing = SocialViewerExchange.objects.filter(event_digest=event).first()
    if existing:
        return existing if existing.publication_id == pub.pk else None
    intent, language = meta.classify(text)
    reply = meta.answer(intent, language, val["destination"], pub.run.gap.shortfall) if val is not None else ""
    if intent == "stop":
        stage, reply = "opted_out", ""
    elif prior_opt_out(pub, channel, viewer):
        stage, reply = "blocked", ""
    elif at < timezone.now() - timedelta(hours=23, minutes=45):
        stage, reply = "blocked", ""
    elif not reply:
        stage = "escalated"
    elif SocialViewerExchange.objects.filter(publication__page_id=pub.page_id, publication__mode=pub.mode,
            channel=channel, viewer_digest=viewer, created_at__gte=timezone.now()-timedelta(hours=24),
            status__in=["queued", "sending", "simulated", "sent", "uncertain"]).exists():
        stage, reply = "blocked", ""
    else:
        stage = "queued"
    row = SocialViewerExchange.objects.create(publication=pub, channel=channel, event_digest=event,
        viewer_digest=viewer, target_id=target if stage == "queued" and pub.mode == "live" else "",
        received_at=at, language=language, intent=intent, reply=reply, status=stage)
    return row


def simulate(ctx, publication_id, channel, event_id, viewer_id, message):
    with transaction.atomic():
        ngo = require_officer(ctx)
        pub = get_pub(ngo, publication_id)
        if pub.mode != "sandbox":
            raise ValidationError("Synthetic events are sandbox only.")
        row = ingest(ctx, pub.pk, channel, event_id, viewer_id, event_id, message, timezone.now())
        return exchange_status(row) if row else None


@transaction.atomic
def claim_exchange(actor_id, ngo_id, exchange_id, require_enabled=False):
    ctx = officer_context(actor_id, ngo_id)
    ngo = require_officer(ctx)
    row = SocialViewerExchange.objects.select_for_update().filter(pk=exchange_id,
        publication__in=scoped(ngo)).select_related("publication").first()
    if require_enabled and not enabled(actor_id, ngo_id):
        return None, "paused"
    if not row or row.status != "queued":
        return None, row.status if row else "not_found"
    pub = row.publication
    try:
        val = live_reply_package(ctx, ngo, pub) if pub.mode == "live" else check_approved(ctx, ngo, pub)
        # Re-evaluate donor guidance and opt-out immediately before dispatch.
        if (pub.status != ("simulated" if pub.mode == "sandbox" else "published")
                or prior_opt_out(pub, row.channel, row.viewer_digest)
                or row.received_at < timezone.now() - timedelta(hours=23, minutes=45)
                or not row.reply or row.reply != meta.answer(row.intent, row.language, val["destination"], pub.run.gap.shortfall)
                or (pub.mode == "live" and not meta.engagement_enabled())):
            raise ValidationError("Reply not authorized.")
    except (APIException, meta.SocialConfigError, OSError):
        row.status, row.target_id = "blocked", ""
        row.save(update_fields=["status", "target_id", "updated_at"])
        return None, row.status
    if pub.mode == "sandbox":
        row.status, row.receipt_id = "simulated", f"sandbox:reply:{row.pk}"
        row.save(update_fields=["status", "receipt_id", "updated_at"])
        return None, row.status
    row.status = "sending"
    target = row.target_id
    row.target_id = ""  # discard raw recipient even if the process crashes during send
    row.save(update_fields=["status", "target_id", "updated_at"])
    return (pub.page_id, row.channel, target, row.reply, val), row.status


def dispatch_exchange(actor_id, ngo_id, exchange_id, require_enabled=False):
    request, stage = claim_exchange(actor_id, ngo_id, exchange_id, require_enabled)
    if not request:
        return stage
    page, channel, target, reply, package = request
    receipt, status = "", "uncertain"
    try:
        if require_enabled and not enabled(actor_id, ngo_id):
            status = "blocked"
        else:
            try:
                connector = accounts.connector(ngo_id, page, package)
            except meta.SocialConfigError:
                status = "blocked"
            else:
                receipt = connector.reply_comment(target, reply) if channel == "comment" else connector.reply_messenger(target, reply)
                status = "sent"
    except Exception:
        pass
    SocialViewerExchange.objects.filter(pk=exchange_id, status="sending").update(
        status=status, receipt_id=receipt, updated_at=timezone.now())
    return status


def poll_comments(actor_id, ngo_id, publication_id):
    if not meta.engagement_enabled():
        return 0
    with transaction.atomic():
        ctx = officer_context(actor_id, ngo_id)
        ngo = require_officer(ctx)
        pub = get_pub(ngo, publication_id)
        if pub.mode != "live" or pub.status != "published":
            return 0
        check_live_observation(ngo, pub)
        page, receipt = pub.page_id, pub.receipt_id
    count = 0
    for event in accounts.connector(ngo_id, page).comments(receipt):
        if not isinstance(event, dict):
            continue
        sender = event.get("from")
        sender = sender.get("id") if isinstance(sender, dict) else None
        event_id = event.get("id")
        if not meta.numeric_id(sender) or sender == page or not isinstance(event_id, str) or not re.fullmatch(r"[0-9_]{1,100}", event_id) or event.get("can_comment") is not True:
            continue
        try:
            at = parse_datetime(event.get("created_time", ""))
            if at is None or timezone.is_naive(at):
                continue
            row = ingest(officer_context(actor_id, ngo_id), publication_id, "comment", event_id, sender, event_id, event.get("message"), at)
            count += bool(row)
        except (APIException, ValueError, TypeError):
            continue
    return count


def poll_messenger(actor_id, ngo_id):
    """Local, explicitly opted-in pull alternative to signed HTTPS webhooks.

    Read at most one bounded page of conversations; only the newest unambiguous
    inbound text per thread is a candidate. If the Page has since answered, skip
    it. The ordinary ingest/outbox owns opt-outs, deduplication and reply policy.
    """
    if not meta.messenger_poll_enabled() or not accounts.live_enabled_for(ngo_id):
        return 0
    with transaction.atomic():
        ctx = officer_context(actor_id, ngo_id)
        ngo = require_officer(ctx)
        pub = scoped(ngo).filter(mode="live", status="published", decision="approved").exclude(
            receipt_id="").order_by("-pk").first()
        if not pub:
            return 0
        # Observe older confirmed posts, but the normal ingest path will escalate
        # rather than reply when the original campaign facts are no longer current.
        check_live_observation(ngo, pub)
        page, publication_id = pub.page_id, pub.pk
        created_at = pub.created_at
    # At most one request per minute per Page/NGO per cache. Deduplication remains
    # in PostgreSQL, so cache eviction/restarts must never duplicate a send.
    if not cache.add(f"caregrid:messenger-poll:{ngo_id}:{page}", 1, timeout=60):
        return 0
    count = 0
    for thread in accounts.connector(ngo_id, page).pending_messenger_threads():
        messages = thread.get("messages")
        data = messages.get("data") if isinstance(messages, dict) else None
        if not isinstance(data, list) or not data:
            continue
        parsed = []
        for event in data[:8]:
            if not isinstance(event, dict):
                break
            try:
                at = parse_datetime(event.get("created_time", ""))
            except (ValueError, TypeError):
                break
            sender = event.get("from")
            sender = sender.get("id") if isinstance(sender, dict) else None
            if at is None or timezone.is_naive(at) or not meta.numeric_id(sender) or not meta.safe_id(event.get("id")):
                break
            parsed.append((at, sender, event))
        else:
            if not parsed:
                continue
            parsed.sort(key=lambda item: item[0], reverse=True)
            at, sender, event = parsed[0]
            # Ambiguous same-second ordering fails closed. No old/unsolicited DMs.
            if (len(parsed) > 1 and parsed[1][0] == at) or sender == page or at < created_at or at < timezone.now()-timedelta(hours=23, minutes=45):
                continue
            text = event.get("message")
            if not isinstance(text, str) or not text.strip():
                continue
            try:
                row = ingest(officer_context(actor_id, ngo_id), publication_id, "messenger",
                             event["id"], sender, sender, text, at)
                count += bool(row)
            except (APIException, ValueError, TypeError):
                continue
    return count


def ingest_messenger(payload):
    """Only signed, inbound Page text events; no proactive messages or attachments."""
    if not meta.engagement_enabled() or not isinstance(payload, dict) or payload.get("object") != "page":
        return 0
    entries = payload.get("entry", [])
    if not isinstance(entries, list):
        return 0
    mapping = accounts.page_mapping()
    count = 0
    for entry in entries[:100]:
        if not isinstance(entry, dict) or entry.get("id") not in mapping:
            continue
        page = entry["id"]
        ngo_id = mapping[page]
        # Page-level assistance only. Do not claim that a DM is attributable to a campaign.
        pub = VideoSocialPublication.objects.filter(page_id=page, mode="live", status="published",
            run__gap__need__ngo_id=ngo_id, run__gap__budget__ngo_id=ngo_id).order_by("-pk").first()
        if not pub or not isinstance(entry.get("messaging"), list):
            continue
        for event in entry["messaging"][:100]:
            if not isinstance(event, dict):
                continue
            sender, recipient, msg = event.get("sender"), event.get("recipient"), event.get("message")
            if not all(isinstance(x, dict) for x in (sender, recipient, msg)):
                continue
            if recipient.get("id") != page or not meta.numeric_id(sender.get("id")) or sender["id"] == page or msg.get("is_echo") or not meta.safe_id(msg.get("mid")):
                continue
            try:
                at = datetime.fromtimestamp(int(event["timestamp"]) / 1000, tz=utc.utc)
                ctx = officer_context(pub.approved_by_id, ngo_id)
                row = ingest(ctx, pub.pk, "messenger", msg["mid"], sender["id"], sender["id"], msg.get("text"), at)
                count += bool(row)
            except (APIException, ValueError, TypeError, KeyError, OSError, OverflowError):
                continue
    return count


def enabled(actor_id, ngo_id):
    from fundraising_supervisor.models import AgentTenantConfig
    return AgentTenantConfig.objects.filter(ngo_id=ngo_id, actor_id=actor_id, enabled=True).exists()


def worker_tick(actor_id, ngo_id, limit=10, require_enabled=False):
    with transaction.atomic():
        ctx = officer_context(actor_id, ngo_id)
        ngo = require_officer(ctx)
        qs = scoped(ngo)
        if require_enabled and not enabled(actor_id, ngo_id):
            return {"paused": True}
        # A process can crash after a remote write. Never replay an ambiguous send.
        cutoff = timezone.now() - timedelta(minutes=15)
        qs.filter(status="sending", updated_at__lt=cutoff).update(
            status="uncertain", last_error="interrupted_remote_write", updated_at=timezone.now())
        SocialViewerExchange.objects.filter(publication__in=qs, status="sending", updated_at__lt=cutoff).update(
            status="uncertain", target_id="", updated_at=timezone.now())
        work = qs if accounts.live_enabled_for(ngo_id) else qs.filter(mode="sandbox")
        awaiting = FundraisingAgentRun.objects.select_for_update(of=("self",)).filter(
            gap__need__ngo=ngo, gap__budget__ngo=ngo, stage="awaiting_review",
            review_notified_at__isnull=True).exclude(social_publications__decision="approved").order_by("pk")[:limit]
        notified = []
        for run in awaiting:
            notice(ctx.user, f"CareGrid fundraising video #{run.pk} is ready for your review. Open Fundraising → Social media connections to inspect the video and decide.")
            run.review_notified_at = timezone.now()
            run.save(update_fields=["review_notified_at"])
            notified.append(run.pk)
        queued = list(work.filter(status="queued", scheduled_for__lte=timezone.now()).order_by("scheduled_for", "pk").values_list("pk", flat=True)[:limit])
        submitted = list(work.filter(status="submitted").order_by("updated_at").values_list("pk", flat=True)[:limit])
        live = list(work.filter(mode="live", status="published").order_by(F("last_comment_poll_at").asc(nulls_first=True), "pk").values_list("pk", flat=True)[:limit])
    stats = {"publications": [], "replies": [], "comment_poll_errors": 0, "comment_events_seen": 0,
             "messenger_events_seen": 0, "messenger_poll_errors": 0, "review_notified": notified}
    for pk in queued:
        stats["publications"].append([pk, dispatch_publication(actor_id, ngo_id, pk, require_enabled)])
    for pk in submitted:
        stats["publications"].append([pk, refresh_publication(actor_id, ngo_id, pk)])
    for pk in live:
        if require_enabled and not enabled(actor_id, ngo_id):
            break
        # Avoid hammering Meta every 15 seconds; each approved post is polled
        # at most once per minute, with oldest poll first above.
        if not meta.engagement_enabled() or not qs.filter(pk=pk).filter(
                Q(last_comment_poll_at__isnull=True) | Q(last_comment_poll_at__lte=timezone.now()-timedelta(seconds=60))).update(last_comment_poll_at=timezone.now()):
            continue
        try:
            stats["comment_events_seen"] += poll_comments(actor_id, ngo_id, pk)
        except (APIException, meta.SocialConfigError, meta.SocialRemoteError):
            stats["comment_poll_errors"] += 1
    if meta.messenger_poll_enabled() and (not require_enabled or enabled(actor_id, ngo_id)):
        try:
            stats["messenger_events_seen"] = poll_messenger(actor_id, ngo_id)
        except (APIException, meta.SocialConfigError, meta.SocialRemoteError):
            stats["messenger_poll_errors"] += 1
    SocialViewerExchange.objects.filter(publication__in=scoped(ngo), status="queued",
        received_at__lt=timezone.now()-timedelta(hours=23, minutes=45)).update(status="blocked", target_id="", updated_at=timezone.now())
    reply_work = work if meta.engagement_enabled() else work.filter(mode="sandbox")
    ids = list(SocialViewerExchange.objects.filter(publication__in=reply_work, status="queued").order_by("received_at").values_list("pk", flat=True)[:limit])
    for pk in ids:
        stats["replies"].append([pk, dispatch_exchange(actor_id, ngo_id, pk, require_enabled)])
    return stats
