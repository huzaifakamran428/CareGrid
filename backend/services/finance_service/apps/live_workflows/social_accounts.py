"""NGO-owned encrypted credentials, expiring OAuth state, and connector binding."""
from datetime import timedelta
import hashlib
import json
import os
import secrets
from uuid import UUID
from cryptography.fernet import Fernet, InvalidToken
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError, PermissionDenied, Throttled
from ai_services.fundraising_service import social_connector as meta, meta_oauth as oauth
from mobile_api.workflow_common import audit
from .fundraising import require_officer
from .models import SocialAccount, SocialOAuthFlow, SocialConnectionAttempt, VideoSocialPublication, SocialViewerExchange


def cipher():
    try:
        return Fernet(os.environ["CAREGRID_SOCIAL_TOKEN_KEY"].encode("ascii"))
    except (KeyError, ValueError, UnicodeError):
        raise meta.SocialConfigError("Configure a persistent social credential encryption key.") from None


def encrypt(value):
    return cipher().encrypt(json.dumps(value, ensure_ascii=False).encode()).decode()


def decrypt(value):
    try:
        return json.loads(cipher().decrypt(value.encode()).decode())
    except (InvalidToken, ValueError, UnicodeError, TypeError):
        raise meta.SocialConfigError("Stored credentials are unavailable; reconnect the Page.") from None


def cleanup():
    now = timezone.now()
    SocialOAuthFlow.objects.filter(expires_at__lte=now, status__in=["pending", "exchanging", "choose"]).update(
        candidates_ciphertext="", status="expired")
    SocialOAuthFlow.objects.filter(expires_at__lt=now-timedelta(days=1)).delete()
    SocialConnectionAttempt.objects.filter(created_at__lt=now-timedelta(days=1)).delete()


def readiness():
    result = {"manual": False, "oauth": False, "publishing": os.getenv("CAREGRID_SOCIAL_LIVE") == "1",
              "engagement": meta.engagement_enabled(), "insights": os.getenv("CAREGRID_SOCIAL_INSIGHTS_LIVE") == "1",
              "messenger_poll": meta.messenger_poll_enabled()}
    for mode in ("manual", "oauth"):
        try:
            cipher()
            oauth.config(oauth=mode == "oauth")
            result[mode] = True
        except (meta.SocialConfigError, ValueError):
            pass
    result["redirect_uri"] = os.getenv("CAREGRID_META_REDIRECT_URI", "") if result["oauth"] else ""
    result["permissions"] = oauth.SCOPES
    return result


def reserve(ctx):
    """Serialize connection attempts per NGO (database, not process-local cache)."""
    with transaction.atomic():
        ngo = require_officer(ctx)
        type(ngo).objects.select_for_update().get(pk=ngo.pk)
        now = timezone.now()
        if SocialConnectionAttempt.objects.filter(ngo=ngo, created_at__gte=now-timedelta(minutes=10)).count() >= 6:
            raise Throttled(wait=600)
        SocialConnectionAttempt.objects.create(ngo=ngo)
        return ngo.pk, ngo.membership_access_version


def fresh_officer(ctx, ngo_id, version):
    from .agent import officer_context
    current = officer_context(ctx.user.pk, ngo_id)
    ngo = require_officer(current)
    if ngo.membership_access_version != version:
        raise PermissionDenied("Membership changed; sign in and reconnect.")
    return current, ngo


def start(ctx):
    cipher()
    oauth.config(oauth=True)
    ngo_id, version = reserve(ctx)
    state = secrets.token_urlsafe(32)
    with transaction.atomic():
        ctx, ngo = fresh_officer(ctx, ngo_id, version)
        type(ngo).objects.select_for_update().get(pk=ngo.pk)
        SocialOAuthFlow.objects.filter(ngo=ngo, actor=ctx.user, status__in=["pending", "exchanging", "choose"]).update(
            status="expired", candidates_ciphertext="")
        flow = SocialOAuthFlow.objects.create(ngo=ngo, actor=ctx.user, membership_version=version,
            state_digest=hashlib.sha256(state.encode()).hexdigest(), expires_at=timezone.now()+timedelta(minutes=10))
    return {"flow_id": str(flow.pk), "authorization_url": oauth.authorization_url(state)}


def callback(ctx, state, code):
    if not isinstance(state, str) or len(state) != 43 or not state.isascii():
        raise ValidationError("Invalid connection session.")
    h = hashlib.sha256(state.encode()).hexdigest()
    with transaction.atomic():
        ngo = require_officer(ctx)
        flow = SocialOAuthFlow.objects.select_for_update().filter(ngo=ngo, actor=ctx.user, state_digest=h,
            expires_at__gt=timezone.now(), status="pending", membership_version=ngo.membership_access_version).first()
        if not flow:
            raise ValidationError("Connection session expired; start again.")
        flow.status = "exchanging"
        flow.save(update_fields=["status"])
    try:
        candidates = oauth.discover_pages(code)
        if not candidates:
            raise meta.SocialConfigError("No Pages with publishing access were found.")
        encrypted = encrypt(candidates)
        with transaction.atomic():
            current, ngo = fresh_officer(ctx, flow.ngo_id, flow.membership_version)
            if not SocialOAuthFlow.objects.filter(pk=flow.pk, status="exchanging", expires_at__gt=timezone.now()).update(
                    status="choose", candidates_ciphertext=encrypted):
                raise ValidationError("Connection session expired; start again.")
    except Exception:
        SocialOAuthFlow.objects.filter(pk=flow.pk, status="exchanging").update(status="failed", candidates_ciphertext="")
        raise


def public_account(row):
    if not row:
        return None
    expired = bool(row.expires_at and row.expires_at <= timezone.now())
    return {"id": row.pk, "page_id": row.page_id, "name": row.display_name, "connected": row.active and not expired,
            "status": "expired" if row.active and expired else "connected" if row.active else "disconnected",
            "expires_at": row.expires_at, "permissions": row.scopes, "messenger_subscribed": row.messenger_subscribed,
            "updated_at": row.updated_at}


def pending(ctx, ngo):
    flows = SocialOAuthFlow.objects.filter(ngo=ngo, actor=ctx.user, membership_version=ngo.membership_access_version,
        expires_at__gt=timezone.now()).order_by("-created_at")[:5]
    result = []
    for flow in flows:
        pages = []
        if flow.status == "choose":
            try:
                pages = [{"page_id": v["page_id"], "name": v["name"]} for v in decrypt(flow.candidates_ciphertext)]
            except meta.SocialConfigError:
                continue
        result.append({"id": str(flow.pk), "status": flow.status, "pages": pages})
    return result


def scope_pubs(ngo):
    return VideoSocialPublication.objects.filter(run__gap__need__ngo=ngo, run__gap__budget__ngo=ngo, mode="live")


def invalidate(ngo):
    pubs = scope_pubs(ngo)
    pubs.filter(status="queued").update(status="blocked", last_error="account_changed", updated_at=timezone.now())
    SocialViewerExchange.objects.filter(publication__in=pubs, status="queued").update(
        status="blocked", target_id="", updated_at=timezone.now())


def persist(ctx, ngo_id, version, info, token, flow_id=None):
    try:
        with transaction.atomic():
            ctx, ngo = fresh_officer(ctx, ngo_id, version)
            type(ngo).objects.select_for_update().get(pk=ngo.pk)
            if flow_id and not SocialOAuthFlow.objects.select_for_update().filter(pk=flow_id, ngo=ngo,
                    actor=ctx.user, status="choose", expires_at__gt=timezone.now()).exists():
                raise ValidationError("Connection session expired; start again.")
            row = SocialAccount.objects.select_for_update().filter(ngo=ngo).first()
            page = info["page_id"]
            if row and row.page_id != page:
                raise ValidationError("This NGO has a reserved Page. Contact the system administrator to transfer its binding.")
            if any(pid == page and nid != str(ngo.pk) for nid, pid in meta.pages().items()):
                raise ValidationError("This Page is already reserved.")
            if SocialAccount.objects.filter(page_id=page).exclude(ngo=ngo).exists():
                raise ValidationError("This Page is already reserved.")
            same_credential = False
            if active(row) and set(row.scopes) == set(info["scopes"]):
                try:
                    same_credential = secrets.compare_digest(decrypt(row.token_ciphertext), token)
                except (meta.SocialConfigError, TypeError):
                    pass
            if same_credential:
                # Verifying the same token must not invalidate reviewed content
                # or drop a working Messenger subscription.
                row.display_name, row.expires_at = info["name"], info["expires_at"]
                row.save(update_fields=["display_name", "expires_at", "updated_at"])
            else:
                if row is None:
                    row = SocialAccount(ngo=ngo, page_id=page, connected_by=ctx.user)
                else:
                    row.revision += 1
                row.display_name, row.scopes, row.expires_at = info["name"], info["scopes"], info["expires_at"]
                row.token_ciphertext, row.active, row.connected_by = encrypt(token), True, ctx.user
                row.messenger_subscribed = False
                row.save()
                invalidate(ngo)
            SocialOAuthFlow.objects.filter(ngo=ngo, status__in=["pending", "exchanging", "choose"]).update(
                status="expired", candidates_ciphertext="")
            if flow_id:
                SocialOAuthFlow.objects.filter(pk=flow_id).update(status="completed", candidates_ciphertext="")
            audit(ctx, "fundraising.social.connected", row)
            return public_account(row)
    except IntegrityError:
        raise ValidationError("Page already reserved or connection changed; reload.") from None


def manual(ctx, page_token):
    cipher()
    ngo_id, version = reserve(ctx)
    info, resolved = oauth.resolve_manual_token(page_token)
    if info is not None:
        return persist(ctx, ngo_id, version, info, resolved)
    # Same permission/membership/expiry protections as the OAuth chooser.
    encrypted = encrypt(resolved)
    with transaction.atomic():
        ctx, ngo = fresh_officer(ctx, ngo_id, version)
        type(ngo).objects.select_for_update().get(pk=ngo.pk)
        SocialOAuthFlow.objects.filter(ngo=ngo, status__in=["pending", "exchanging", "choose"]).update(
            status="expired", candidates_ciphertext="")
        flow = SocialOAuthFlow.objects.create(ngo=ngo, actor=ctx.user, membership_version=version,
            state_digest=hashlib.sha256(secrets.token_bytes(32)).hexdigest(),
            expires_at=timezone.now()+timedelta(minutes=10), status="choose", candidates_ciphertext=encrypted)
        return {"status": "choose", "flow_id": str(flow.pk),
                "pages": [{"page_id": page["page_id"], "name": page["name"]} for page in resolved]}


def confirm(ctx, flow_id, page_id):
    if not meta.numeric_id(page_id):
        raise ValidationError("Select an available Page.")
    try:
        flow_id = UUID(str(flow_id))
    except (TypeError, ValueError):
        raise ValidationError("Invalid connection session.") from None
    ngo_id, version = reserve(ctx)
    flow = SocialOAuthFlow.objects.filter(pk=flow_id, ngo_id=ngo_id, actor=ctx.user, status="choose",
        membership_version=version, expires_at__gt=timezone.now()).first()
    if not flow:
        raise ValidationError("Connection session expired; start again.")
    token = next((v["token"] for v in decrypt(flow.candidates_ciphertext) if v["page_id"] == page_id), None)
    if not token:
        raise ValidationError("Select an available Page.")
    return persist(ctx, ngo_id, version, oauth.inspect_page(token, page_id), token, flow_id)


@transaction.atomic
def disconnect(ctx):
    ngo = require_officer(ctx)
    type(ngo).objects.select_for_update().get(pk=ngo.pk)
    row = SocialAccount.objects.select_for_update().filter(ngo=ngo).first()
    if not row:
        # Reserve legacy identity so it cannot silently resume from environment.
        page = meta.pages().get(str(ngo.pk))
        if not page:
            raise ValidationError("No connected Page.")
        if SocialAccount.objects.filter(page_id=page).exists():
            raise ValidationError("Page is reserved by another NGO.")
        row = SocialAccount(ngo=ngo, page_id=page, display_name="Legacy Facebook Page", connected_by=ctx.user)
    row.active, row.token_ciphertext, row.scopes, row.messenger_subscribed = False, "", [], False
    row.revision += 1
    row.save()
    SocialOAuthFlow.objects.filter(ngo=ngo, status__in=["pending", "exchanging", "choose"]).update(status="expired", candidates_ciphertext="")
    invalidate(ngo)
    audit(ctx, "fundraising.social.disconnected", row)
    return public_account(row)


def active(row):
    return row and row.active and (not row.expires_at or row.expires_at > timezone.now())


def live_enabled_for(ngo_id):
    selected = os.getenv("CAREGRID_LIVE_NGO_ID", "")
    return os.getenv("CAREGRID_SOCIAL_LIVE") == "1" and (not selected or str(ngo_id) == selected)


def binding(ngo_id, mode):
    if mode == "sandbox":
        return {"page_id": meta.page_for(ngo_id, mode)}
    if mode != "live" or not live_enabled_for(ngo_id):
        raise meta.SocialConfigError("Live social publishing is disabled for this NGO.")
    row = SocialAccount.objects.filter(ngo_id=ngo_id).first()
    if row:
        if not active(row):
            raise meta.SocialConfigError("Connect or renew the NGO's Facebook Page.")
        return {"page_id": row.page_id, "connection_id": row.pk, "connection_revision": row.revision}
    page = meta.page_for(ngo_id, mode)
    if SocialAccount.objects.filter(page_id=page).exists():
        raise meta.SocialConfigError("Page already reserved.")
    return {"page_id": page}


def connector(ngo_id, page, package=None):
    bind = binding(ngo_id, "live")
    if page != bind["page_id"] or (package is not None and any(package.get(k) != bind.get(k)
            for k in ("page_id", "connection_id", "connection_revision"))):
        raise meta.SocialConfigError("Page or connection revision changed.")
    if "connection_id" in bind:
        row = SocialAccount.objects.filter(pk=bind["connection_id"], revision=bind["connection_revision"], active=True).first()
        if not active(row):
            raise meta.SocialConfigError("Page connection changed.")
        return meta.Facebook(page, token=decrypt(row.token_ciphertext), scopes=row.scopes)
    return meta.Facebook(page)


def page_mapping():
    mapping = {page: ngo for ngo, page in meta.pages().items()}
    for row in SocialAccount.objects.all().only("ngo_id", "page_id", "active", "expires_at", "messenger_subscribed"):
        mapping = {page: ngo for page, ngo in mapping.items() if ngo != str(row.ngo_id) and page != row.page_id}
        if active(row) and row.messenger_subscribed:
            mapping[row.page_id] = str(row.ngo_id)
    selected = os.getenv("CAREGRID_LIVE_NGO_ID", "")
    return {page: ngo for page, ngo in mapping.items() if not selected or ngo == selected}


def subscribe(ctx):
    ngo_id, version = reserve(ctx)
    row = SocialAccount.objects.filter(ngo_id=ngo_id).first()
    if not active(row) or not {"pages_messaging", "pages_manage_metadata", "pages_show_list"}.issubset(row.scopes):
        raise ValidationError("Reconnect with Page messaging and metadata permissions.")
    if not live_enabled_for(ngo_id) or not meta.engagement_enabled() or len(os.getenv("CAREGRID_META_VERIFY_TOKEN", "")) < 16:
        raise ValidationError("The server has not enabled and configured Messenger webhooks.")
    oauth.subscribe(row.page_id, decrypt(row.token_ciphertext))
    with transaction.atomic():
        current, ngo = fresh_officer(ctx, ngo_id, version)
        updated = SocialAccount.objects.filter(pk=row.pk, active=True, revision=row.revision).update(
            messenger_subscribed=True, updated_at=timezone.now())
        if not updated:
            raise ValidationError("Connection changed; reconnect and subscribe again.")
        audit(current, "fundraising.social.messenger_subscribed", row)
    return public_account(SocialAccount.objects.get(pk=row.pk))
