"""CAR-310 A6: deterministic bilingual retrieval of approved campaign FAQs only."""
import unicodedata
from django.db import transaction
from django.utils.crypto import salted_hmac
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError

from mobile_api.workflow_common import audit, context, get, require
from mobile_api.welfare import lock_scope
from .campaigns import parse_key
from .fundraising import require_officer
from .models import DonorFAQ, DonorExchange
from .reviews import approved_asset, scoped_reviews

ESCALATION = {
    "en": "I do not have an approved answer. Please contact your assigned NGO through CareGrid.",
    "ur": "اس سوال کا منظور شدہ جواب دستیاب نہیں۔ براہ کرم کیئر گرڈ کے ذریعے اپنی متعلقہ این جی او سے رابطہ کریں۔",
}


def faq_content(asset):
    data = asset.payload
    amount = data["shortfall"]
    url = data["donation_destination"]
    return {
        "purpose": {
            "en": {"question": "What is the campaign for?", "answer": "This approved campaign supports monthly welfare subsidy needs."},
            "ur": {"question": "یہ مہم کس لیے ہے؟", "answer": "یہ منظور شدہ مہم ماہانہ فلاحی امداد کی ضروریات کے لیے ہے۔"},
        },
        "funding_gap": {
            "en": {"question": "What is the funding gap?", "answer": f"The verified funding shortfall for this approved campaign is PKR {amount}."},
            "ur": {"question": "مالی کمی کتنی ہے؟", "answer": f"اس منظور شدہ مہم کی تصدیق شدہ مالی کمی PKR {amount} ہے۔"},
        },
        "donation": {
            "en": {"question": "How can I donate?", "answer": f"Approved donation destination: {url}. CareGrid does not process your payment." if url else "No verified donation destination is configured. Contact your NGO through CareGrid. No payment has been initiated."},
            "ur": {"question": "میں عطیہ کیسے دے سکتا ہوں؟", "answer": f"منظور شدہ عطیہ لنک: {url}۔ کیئر گرڈ ادائیگی نہیں کرتا۔" if url else "تصدیق شدہ عطیہ لنک دستیاب نہیں۔ کیئر گرڈ کے ذریعے اپنی این جی او سے رابطہ کریں۔ کوئی ادائیگی شروع نہیں کی گئی۔"},
        },
    }


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split()).rstrip(" ?؟.!۔")


def sponsor_scope(ctx):
    require(ctx, "sponsor")
    if ctx.ngo is None:
        raise PermissionDenied("Sponsor at an active NGO required.")
    fresh = context(ctx.user)
    if fresh.role != "sponsor" or fresh.ngo is None or fresh.ngo.pk != ctx.ngo.pk:
        raise PermissionDenied("Sponsor membership changed.")
    return lock_scope(fresh)


def verified_source(ngo, approval):
    # Revalidate the original officer's CURRENT authority solely for read-only
    # source validation; this never attributes a donor request or action to them.
    try:
        reviewer_ctx = context(approval.reviewed_by)
        if reviewer_ctx.ngo is None or reviewer_ctx.ngo.pk != ngo.pk:
            raise PermissionDenied("Reviewer membership changed.")
        require_officer(reviewer_ctx)
        return approved_asset(reviewer_ctx, ngo, approval)
    except APIException as exc:
        raise ValidationError("Approved campaign information is no longer available.") from exc


def checked_faqs(approval, asset):
    expected = faq_content(asset)
    rows = {row.code: row for row in DonorFAQ.objects.filter(approval=approval)}
    if set(rows) != set(expected):
        raise ValidationError("Approved FAQ set is not available.")
    for code, value in expected.items():
        row = rows[code]
        if row.content_digest != asset.content_digest or row.content != value:
            raise ValidationError("FAQ integrity verification failed.")
    return rows


@transaction.atomic
def approve_faqs(ctx, *, approval_id, expected_digest, confirmed):
    ngo = require_officer(ctx)
    approval = get(scoped_reviews(ngo), approval_id)
    asset = approved_asset(ctx, ngo, approval)
    if confirmed is not True or expected_digest != asset.content_digest:
        raise ValidationError("Confirm the exact campaign and FAQ set before enabling donor answers.")
    if DonorFAQ.objects.filter(approval=approval).exists():
        return checked_faqs(approval, asset)
    for code, value in faq_content(asset).items():
        row = DonorFAQ.objects.create(approval=approval, code=code,
            content_digest=asset.content_digest, content=value, approved_by=ctx.user)
        audit(ctx, "fundraising.faq.approved", row)
    return checked_faqs(approval, asset)


@transaction.atomic
def faq_preview(ctx, approval_id):
    ngo = require_officer(ctx)
    approval = get(scoped_reviews(ngo), approval_id)
    asset = approved_asset(ctx, ngo, approval)
    return {"approval_id": approval.pk, "content_digest": asset.content_digest,
            "faqs": faq_content(asset), "enabled": DonorFAQ.objects.filter(approval=approval).exists()}


@transaction.atomic
def donor_campaigns(ctx):
    ngo = sponsor_scope(ctx)
    result = []
    approvals = scoped_reviews(ngo).filter(decision="approved", donor_faqs__isnull=False).distinct().order_by("-reviewed_at")[:50]
    for approval in approvals:
        try:
            asset = verified_source(ngo, approval)
            rows = checked_faqs(approval, asset)
        except APIException:
            continue
        result.append({"approval_id": approval.pk, "content_digest": asset.content_digest,
            "questions": {key: {lang: r.content[lang]["question"] for lang in ("en", "ur")} for key, r in rows.items()}})
    return result


def exchange_response(exchange):
    return {"id": exchange.pk, "outcome": exchange.outcome,
            "language": exchange.language, "answer": exchange.answer,
            "source": {"approval_id": exchange.approval_id, "faq_id": exchange.faq_id,
                       "content_digest": exchange.faq.content_digest} if exchange.faq_id else None,
            "human_escalation_required": exchange.outcome == "escalated",
            "payment_initiated": False}


@transaction.atomic
def ask(ctx, *, approval_id, question, language, request_key):
    ngo = sponsor_scope(ctx)
    if not isinstance(language, str) or language not in ESCALATION:
        raise ValidationError("Choose en or ur.")
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 500 or not question.isprintable():
        raise ValidationError("Enter a single question of up to 500 characters.")
    key = parse_key(request_key)
    approval = get(scoped_reviews(ngo), approval_id)
    asset = verified_source(ngo, approval)
    rows = checked_faqs(approval, asset)
    query = normalize(question)
    # Never persist the donor's raw question, which may contain private information.
    query_hash = salted_hmac("caregrid-donor-question", language + ":" + query, algorithm="sha256").hexdigest()
    existing = DonorExchange.objects.filter(approval=approval, actor=ctx.user, request_key=key).first()
    if existing:
        if existing.question_digest != query_hash or existing.language != language:
            raise ValidationError("Request key already used for a different question.")
        return exchange_response(existing)
    selected = next((row for row in rows.values() if normalize(row.content[language]["question"]) == query), None)
    # Strict lookup deliberately escalates any unknown/ambiguous prompt.
    reply = selected.content[language]["answer"] if selected else ESCALATION[language]
    exchange = DonorExchange.objects.create(approval=approval, faq=selected,
        actor=ctx.user, request_key=key, question_digest=query_hash, language=language,
        outcome="answered" if selected else "escalated", answer=reply)
    return exchange_response(exchange)
