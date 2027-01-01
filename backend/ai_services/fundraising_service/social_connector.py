"""Credential-gated Facebook Page adapter. No requests during import or sandbox."""
import hashlib
import hmac
import json
import os
import re
import unicodedata
from uuid import UUID
import httpx


class SocialConfigError(ValueError):
    pass


class SocialRemoteError(RuntimeError):
    """Remote outcome may be ambiguous; callers must never blindly replay a write."""


def numeric_id(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[0-9]{1,40}", value))


def safe_id(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[A-Za-z0-9_:.+=/\-]{1,180}", value))


def ngo_uuid(value):
    """RegistrationApplication uses canonical UUID primary keys, not integer IDs."""
    if not isinstance(value, str):
        return False
    try:
        return str(UUID(value)) == value
    except (ValueError, AttributeError, TypeError):
        return False


def pages():
    try:
        mapping = json.loads(os.getenv("CAREGRID_SOCIAL_PAGES_JSON", "{}"))
        if (not isinstance(mapping, dict) or len(mapping) > 1000
                or not all(ngo_uuid(k) and numeric_id(v) for k, v in mapping.items())
                or len(set(mapping.values())) != len(mapping)):
            raise ValueError()
        return mapping
    except (TypeError, ValueError):
        raise SocialConfigError("Invalid NGO-to-Facebook-Page mapping.") from None


def page_for(ngo_id, mode):
    if mode == "sandbox":
        return "sandbox:" + str(ngo_id)
    if mode != "live" or os.getenv("CAREGRID_SOCIAL_LIVE") != "1":
        raise SocialConfigError("Live social publishing is disabled.")
    page = pages().get(str(ngo_id))
    if not page:
        raise SocialConfigError("No authorized Page configured for this NGO.")
    return page


def engagement_enabled():
    return os.getenv("CAREGRID_SOCIAL_LIVE") == "1" and os.getenv("CAREGRID_SOCIAL_ENGAGEMENT_LIVE") == "1"


def messenger_poll_enabled():
    return engagement_enabled() and os.getenv("CAREGRID_SOCIAL_MESSENGER_POLL") == "1"


def app_secret():
    secret = os.getenv("CAREGRID_META_APP_SECRET", "")
    if not secret or len(secret) < 16:
        raise SocialConfigError("Meta app secret not configured.")
    return secret.encode()


def verify_signature(raw, signature):
    if not isinstance(signature, str) or not re.fullmatch(r"sha256=[0-9a-f]{64}", signature):
        return False
    try:
        wanted = "sha256=" + hmac.new(app_secret(), raw, hashlib.sha256).hexdigest()
        return hmac.compare_digest(wanted, signature)
    except SocialConfigError:
        return False


def fingerprint(page, value, mode):
    data = (page + ":" + value).encode()
    if mode == "live":
        return hmac.new(app_secret(), data, hashlib.sha256).hexdigest()
    return hashlib.sha256(data).hexdigest()


DONATE = {"donate", "how can i donate", "how do i donate", "where can i donate", "donation link",
          "how to donate", "donate link", "i want to donate", "please share donation link",
          "how can i help", "how can i contribute", "how can i support this campaign",
          "donation kaise karun", "donate kaise karoon", "madad kaise karun", "عطیہ", "عطیہ کیسے دیں", "میں عطیہ کیسے دوں", "عطیہ کا لنک", "عطیہ کیسے کریں", "میں مدد کیسے کروں", "عطیہ کرنا چاہتا ہوں"}
THANKS = {"thank you", "thanks", "thank you very much", "jazakallah", "shukriya", "شکریہ", "بہت شکریہ"}
FAQ = {
    "about": {"what is caregrid", "what does caregrid do", "caregrid کیا ہے"},
    "safety": {"is it safe to donate", "is this safe", "how do i donate safely", "محفوظ عطیہ کیسے دیں"},
    "contact": {"how do i contact the ngo", "how can i contact you", "contact ngo", "ادارے سے رابطہ کیسے کریں"},
    "purpose": {"what are the funds for", "why are you raising funds", "what is the campaign for",
                "یہ فنڈز کس لیے ہیں", "یہ مہم کس لیے ہے"},
    "target": {"how much do you need", "what is the funding target", "what is the target amount",
               "how much money is needed", "کتنی رقم درکار ہے", "کتنی رقم چاہیے"},
    "privacy": {"can i share my card details", "can i send my bank details", "can i share my otp",
                "کیا میں کارڈ کی معلومات بھیجوں", "کیا میں او ٹی پی بھیجوں"},
}
STOP = {"stop", "unsubscribe", "no more messages", "please stop", "stop messaging me", "do not contact me", "بند کریں", "پیغامات بند کریں"}


def classify(text):
    """Conservative bilingual exact intent; no external LLM, no raw text retention."""
    if not isinstance(text, str) or len(text) > 500:
        return "unknown", "en"
    lang = "ur" if any("\u0600" <= ch <= "\u06ff" for ch in text) else "en"
    norm = " ".join(unicodedata.normalize("NFKC", text).casefold().strip().rstrip("?!؟۔.").split())
    for intent, values in (("stop", STOP), ("donate", DONATE), ("thanks", THANKS), *FAQ.items()):
        if norm in values:
            return intent, lang
    return "unknown", lang


def answer(intent, language, destination, target_amount=None):
    if intent == "thanks":
        return "Thank you for your interest in supporting community welfare." if language == "en" else "فلاحی خدمات میں دلچسپی لینے کا شکریہ۔"
    if intent == "donate" and destination:
        if language == "ur":
            return "عطیہ دینے کے لیے ادارے کا تصدیق شدہ صفحہ استعمال کریں: " + destination + "۔ یہاں بینک یا کارڈ کی معلومات نہ بھیجیں۔"
        return "Use the NGO's verified donation page: " + destination + ". Please do not share bank or card details in this conversation."
    if intent == "about":
        return "CareGrid helps participating welfare organisations coordinate services and verified fundraising." if language == "en" else "CareGrid فلاحی اداروں کو خدمات اور تصدیق شدہ فنڈ ریزنگ میں تعاون فراہم کرتا ہے۔"
    if intent == "safety":
        return "Use only the NGO’s verified donation page. Never share card details, passwords or OTP codes in comments or messages." if language == "en" else "صرف ادارے کا تصدیق شدہ عطیہ صفحہ استعمال کریں۔ کارڈ کی معلومات، پاس ورڈ یا او ٹی پی شیئر نہ کریں۔"
    if intent == "purpose":
        return ("This campaign supports the NGO's verified welfare funding shortfall for eligible services."
                if language == "en" else "یہ مہم اہل فلاحی خدمات کے لیے ادارے کی تصدیق شدہ مالی کمی پوری کرنے میں مدد دیتی ہے۔")
    if intent == "target":
        # Only the immutable campaign amount supplied by the trusted server.
        from decimal import Decimal
        if not isinstance(target_amount, Decimal) or not target_amount.is_finite() or target_amount <= 0:
            return ""
        amount = f"PKR {target_amount:,.2f}"
        return (f"The original verified campaign target was {amount}. The current funding need may change."
                if language == "en" else f"مہم کا اصل تصدیق شدہ ہدف {amount} تھا۔ موجودہ مالی ضرورت تبدیل ہو سکتی ہے۔")
    if intent == "privacy":
        return ("Never send account credentials, card details or OTPs here. Use the verified donation page."
                if language == "en" else "یہاں اکاؤنٹ، کارڈ یا او ٹی پی کی معلومات نہ بھیجیں۔ تصدیق شدہ عطیہ صفحہ استعمال کریں۔")
    if intent == "contact":
        return "For personal assistance, contact the NGO through its official Page or verified contact details." if language == "en" else "ذاتی مدد کے لیے ادارے کے سرکاری صفحے یا تصدیق شدہ رابطہ معلومات استعمال کریں۔"
    return ""


class Facebook:
    """Explicit Page ID/version and secret-store token; one request per write."""
    def __init__(self, page_id, *, token=None, scopes=None):
        if not numeric_id(page_id) or (token is None and page_id not in pages().values()) or os.getenv("CAREGRID_SOCIAL_LIVE") != "1":
            raise SocialConfigError("Page not authorized for live use.")
        self.page = page_id
        self.version = os.getenv("CAREGRID_META_GRAPH_VERSION", "")
        self.token = os.getenv("CAREGRID_META_PAGE_TOKEN_" + page_id, "") if token is None else token
        self.scopes = scopes
        if not re.fullmatch(r"v[0-9]{1,2}\.[0-9]", self.version) or not self.token or any(ch.isspace() for ch in self.token):
            raise SocialConfigError("Graph API version or Page token not configured.")

    def require_scope(self, name):
        if self.scopes is not None and name not in self.scopes:
            raise SocialConfigError("The connected Page has not granted " + name + ". Reconnect it with the required permission.")

    def _request(self, method, path, *, video=False, **kwargs):
        if not re.fullmatch(r"[A-Za-z0-9_\-]+(?:/[A-Za-z_]+)?", path):
            raise SocialConfigError("Invalid Graph resource.")
        host = "graph-video.facebook.com" if video else "graph.facebook.com"
        if self.scopes is not None:
            params = dict(kwargs.pop("params", {}))
            params["appsecret_proof"] = hmac.new(app_secret(), self.token.encode(), hashlib.sha256).hexdigest()
            kwargs["params"] = params
        try:
            with httpx.Client(timeout=httpx.Timeout(90, connect=10), follow_redirects=False, trust_env=False) as client:
                with client.stream(method, f"https://{host}/{self.version}/{path}",
                                   headers={"Authorization": "Bearer " + self.token}, **kwargs) as response:
                    if response.status_code != 200:
                        raise SocialRemoteError("Meta request not confirmed.")
                    raw = bytearray()
                    for block in response.iter_bytes():
                        raw.extend(block)
                        if len(raw) > 1_000_000:
                            raise SocialRemoteError("Meta response too large.")
            result = json.loads(raw)
            if not isinstance(result, dict) or "error" in result:
                raise SocialRemoteError("Meta request not confirmed.")
            return result
        except (httpx.HTTPError, ValueError, OSError):
            raise SocialRemoteError("Meta request not confirmed.") from None

    def upload(self, stream, caption):
        self.require_scope("pages_manage_posts")
        result = self._request("POST", self.page + "/videos", video=True,
                               data={"description": caption, "published": "true"},
                               files={"source": ("caregrid.mp4", stream, "video/mp4")})
        if not numeric_id(result.get("id")):
            raise SocialRemoteError("Missing confirmed remote video identifier.")
        return result["id"]

    def confirmed(self, video_id):
        if not numeric_id(video_id):
            raise SocialConfigError("Invalid remote video ID.")
        result = self._request("GET", video_id, params={"fields": "id,status,published"})
        return (result.get("id") == video_id and result.get("published") is True
                and isinstance(result.get("status"), dict)
                and result["status"].get("video_status") == "ready")

    def comments(self, video_id):
        self.require_scope("pages_read_engagement")
        if not numeric_id(video_id):
            raise SocialConfigError("Invalid remote video ID.")
        events = []
        after = None
        for _ in range(3):
            params = {"fields": "id,message,from,can_comment,created_time", "limit": 25, "filter": "toplevel", "order": "reverse_chronological"}
            if after:
                params["after"] = after
            result = self._request("GET", video_id + "/comments", params=params)
            data = result.get("data")
            if not isinstance(data, list):
                break
            events.extend(data[:25])
            paging = result.get("paging")
            cursors = paging.get("cursors", {}) if isinstance(paging, dict) else {}
            cursor = cursors.get("after") if isinstance(cursors, dict) else None
            if not isinstance(paging, dict) or not paging.get("next") or not isinstance(cursor, str) or not 1 <= len(cursor) <= 2048 or cursor == after:
                break
            after = cursor
        return events

    def pending_messenger_threads(self):
        """Bounded Page inbox read; only the backend consumes these transient rows.

        Do not follow remote paging URLs or send a new message here. The worker
        checks the latest inbound event, freshness, opt-out and existing replies.
        """
        if not messenger_poll_enabled():
            raise SocialConfigError("Page inbox polling is disabled.")
        for scope in ("pages_messaging", "pages_manage_metadata", "pages_read_engagement"):
            self.require_scope(scope)
        result = self._request("GET", self.page + "/conversations", params={
            "platform": "MESSENGER", "limit": 10,
            "fields": "id,messages.limit(8){id,created_time,from{id},message}"})
        data = result.get("data")
        if not isinstance(data, list):
            raise SocialRemoteError("Page inbox response unavailable.")
        return [thread for thread in data[:10] if isinstance(thread, dict)]

    def reply_comment(self, comment_id, text):
        self.require_scope("pages_manage_engagement")
        if not engagement_enabled() or not re.fullmatch(r"[0-9_]{1,100}", comment_id):
            raise SocialConfigError("Comment replies disabled or invalid target.")
        result = self._request("POST", comment_id + "/comments", data={"message": text})
        if not safe_id(result.get("id")):
            raise SocialRemoteError("No confirmed reply ID.")
        return result["id"]

    def reply_messenger(self, recipient, text):
        self.require_scope("pages_messaging")
        if not engagement_enabled() or not numeric_id(recipient):
            raise SocialConfigError("Messenger replies disabled or invalid target.")
        result = self._request("POST", self.page + "/messages", json={
            "recipient": {"id": recipient}, "messaging_type": "RESPONSE", "message": {"text": text}})
        if result.get("recipient_id") != recipient or not safe_id(result.get("message_id")):
            raise SocialRemoteError("No confirmed message ID.")
        return result["message_id"]

    def lifetime_video_views(self, video_id):
        """Only documented lifetime play metric; unknown on unavailable/invalid data."""
        self.require_scope("read_insights")
        if os.getenv("CAREGRID_SOCIAL_INSIGHTS_LIVE") != "1" or not numeric_id(video_id):
            raise SocialConfigError("Live insights disabled or invalid video ID.")
        result = self._request("GET", video_id + "/video_insights",
                               params={"metric": "total_video_views", "period": "lifetime"})
        data = result.get("data")
        if not isinstance(data, list) or len(data) != 1:
            raise SocialRemoteError("Video insights unavailable.")
        entry = data[0]
        if not isinstance(entry, dict) or entry.get("name") != "total_video_views" or entry.get("period") != "lifetime":
            raise SocialRemoteError("Unexpected video insights.")
        values = entry.get("values")
        if not isinstance(values, list) or len(values) != 1 or not isinstance(values[0], dict):
            raise SocialRemoteError("Video insights unavailable.")
        value = values[0].get("value")
        if type(value) is not int or not 0 <= value <= 10**15:
            raise SocialRemoteError("Invalid video insight count.")
        return value
