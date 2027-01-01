"""NGO evidence checks and human eligibility decisions for the integrated portal."""
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
import json
import re
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError
from django.db.models import Max
from django.utils import timezone
from django.utils.crypto import salted_hmac
from rest_framework.exceptions import ValidationError as APIError

from .models import (Beneficiary, EligibilityReview, RegistrationApplication,
                     RegistrationDocument, BeneficiaryPhoto, NgoActivity)
from .registration import REQUIRED
from .workflow_common import notice

LOCAL = ZoneInfo("Asia/Karachi")


def today():
    return timezone.localdate(timezone=LOCAL)


def version(values):
    return salted_hmac("caregrid.eligibility.v1", json.dumps(values, default=str),
                       algorithm="sha256").hexdigest()


def digits(value):
    return value.replace("-", "").strip()


@dataclass
class Case:
    person: Beneficiary
    documents: dict
    issues: list
    latest: EligibilityReview | None
    fingerprint: str
    card_active: bool

    @property
    def status(self):
        review = self.latest
        if not review:
            return "Awaiting NGO review"
        if review.decision == "clarify":
            return "Clarification requested"
        if review.decision != "confirmed" or not review.valid_through or self.issues or review.evidence_version != self.fingerprint:
            return "Evidence needs review"
        if review.valid_through < today():
            return "Review expired"
        return "Confirmed"

    @property
    def eligible(self):
        return self.status == "Confirmed" and self.card_active

    def summary(self):
        result = {"status": self.status, "eligible": self.eligible,
                  "message": "Contact your NGO for review or corrections."}
        if self.status == "Confirmed":
            result.update(valid_through=self.latest.valid_through, message=self.latest.message)
            if not self.card_active:
                result["message"] = "Contact your NGO to activate or renew your Digital ID."
        elif self.status == "Clarification requested":
            result["message"] = self.latest.message
        return result


def cases(ngo, people):
    """Fetch review metadata in batches. Registration evidence is immutable in the portal."""
    people = list(people)
    user_ids = [p.user_id for p in people]
    apps = {a.user_id: a for a in RegistrationApplication.objects.filter(
        requested_ngo=ngo, user_id__in=user_ids, role="beneficiary", status="approved",
        user__is_active=True)}
    documents = {}
    for app_id, kind, pk in RegistrationDocument.objects.filter(
            application_id__in=[a.pk for a in apps.values()]).values_list("application_id", "kind", "pk"):
        documents.setdefault(app_id, {})[kind] = pk
    counts = Counter(digits(c) for c in Beneficiary.objects.filter(
        ngo_reference=str(ngo.pk)).values_list("cnic", flat=True))
    latest_ids = EligibilityReview.objects.filter(ngo=ngo, beneficiary__in=people).order_by().values(
        "beneficiary_id").annotate(last=Max("pk")).values("last")
    reviews = {r.beneficiary_id: r for r in EligibilityReview.objects.filter(pk__in=latest_ids)}
    photos = dict(BeneficiaryPhoto.objects.filter(beneficiary__in=people).values_list(
        "beneficiary_id", "updated_at"))
    result = {}
    for p in people:
        app = apps.get(p.user_id)
        docs = documents.get(app.pk, {}) if app else {}
        issues = []
        if not app or p.ngo_reference != str(ngo.pk) or p.account_status != "active":
            issues.append("Check the approved application and active account in this NGO.")
        if not re.fullmatch(r"[0-9]{13}", digits(p.cnic)) or (app and digits(p.cnic) != digits(app.cnic)):
            issues.append("Reconcile the CNIC with the original application.")
        if p.cnic and counts[digits(p.cnic)] > 1:
            issues.append("Resolve the duplicate CNIC within this NGO.")
        for kind in REQUIRED["beneficiary"]:
            if kind not in docs:
                issues.append("Missing " + kind.replace("_", " ") + ".")
        fingerprint = version([ngo.pk, p.pk, p.user_id, p.full_name, p.cnic, p.address,
                               photos.get(p.pk), sorted(docs.items()), app.pk if app else None])
        card = bool(p.digital_id and p.digital_id.strip() and p.card_status == "active" and
                    p.issued_at and p.expires_at and p.issued_at <= today() <= p.expires_at)
        result[p.pk] = Case(p, docs, issues, reviews.get(p.pk), fingerprint, card)
    return result


def require_eligible(person, ngo):
    if not cases(ngo, [person])[person.pk].eligible:
        raise APIError("Current NGO eligibility confirmation and an active Digital ID are required.")


def review(ngo, actor, case, data):
    """Called only by the locked NGO-admin view. No automatic approval or rejection."""
    if any(k in data for k in ("automated", "ai", "source", "percentage", "rate")):
        raise ValidationError("An officer must review the evidence personally.")
    decision = data.get("decision")
    policy, message = (data.get(k, "").strip() for k in ("policy", "message"))
    if not 1 <= len(policy) <= 80 or not 1 <= len(message) <= 250:
        raise ValidationError("Provide a policy reference and a short message for the beneficiary.")
    basis, until = "pending", None
    if decision == "confirmed":
        if case.issues:
            raise ValidationError(case.issues)
        if any(data.get(k) != "yes" for k in ("identity", "bills", "need")):
            raise ValidationError("Confirm identity, three months of bills and financial need.")
        basis = data.get("basis")
        if basis not in ("document", "interview") or (basis == "document" and "income_proof" not in case.documents):
            raise ValidationError("Select an available income document or complete an NGO interview.")
        try:
            until = datetime.strptime(data.get("until", ""), "%Y-%m-%d").date()
        except ValueError:
            raise ValidationError("Choose a review expiry date.")
        if until < today():
            raise ValidationError("The review expiry date has already passed.")
    elif decision != "clarify":
        raise ValidationError("Choose confirmation or request clarification.")
    EligibilityReview.objects.create(beneficiary=case.person, ngo=ngo, reviewer=actor,
        decision=decision, policy=policy, basis=basis, message=message, valid_through=until,
        evidence_version=case.fingerprint)
    NgoActivity.objects.create(ngo=ngo, actor=actor, action="eligibility_" + decision,
                               beneficiary_reference=str(case.person.pk))
    notice(case.person.user, "Your NGO updated your eligibility. Check Application Status.")
