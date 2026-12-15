"""Authoritative Sprint 2 domain writes using the handbook's owning models.

Internal service boundary only. Actor identities/roles must be verified by the
identity service before constructing Actor; never deserialize Actor from an HTTP
body. Cross-service identity creation, document upload and audit delivery are
separate operations. This module does not write mobile projections.
"""
from dataclasses import dataclass
from datetime import date, timedelta
from calendar import monthrange
from uuid import UUID, uuid4
from django.apps import apps
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

def model(label):
    return apps.get_model(label)

@dataclass(frozen=True)
class Actor:
    user_id: UUID
    role: str

    def __post_init__(self):
        if not isinstance(self.user_id, UUID):
            raise ValueError("Verified UUID identity required.")

def require_role(actor, *roles):
    if not isinstance(actor, Actor) or actor.role not in roles:
        raise PermissionDenied("Operation not authorized.")

def create(label, **fields):
    obj = model(label)(**fields)
    obj.full_clean()
    obj.save(force_insert=True)
    return obj

def storage_ref(value):
    # Storage service must supply opaque, protected references, not public URLs.
    if not isinstance(value, str) or not value.strip() or len(value)>1000 or "://" in value or value.startswith(("/", ".")) or ".." in value.split("/"):
        raise ValidationError("A protected storage reference is required.")
    return value.strip()

def documents(values, required, optional=()):
    if not isinstance(values, dict) or not set(required)<=set(values) or set(values)-set(required)-set(optional):
        raise ValidationError("Missing or unexpected document types.")
    return {kind:storage_ref(ref) for kind,ref in values.items()}

def history(sub, actor, action, previous):
    return create("subscription_licensing.SubscriptionHistory", subscription=sub, action=action, previous_status=previous, new_status=sub.subscription_status, changed_by_reference_id=actor.user_id)

@transaction.atomic
def submit_ngo(actor, *, name, registration_number, email, phone, address, description, contact_person, docs, logo=None, website=None):
    require_role(actor,"ngo_owner")
    refs=documents(docs,("identity","registration"))
    if not all(isinstance(v,str) and v.strip() for v in (name,registration_number,address,description,contact_person)):
        raise ValidationError("Required organization and profile fields must not be empty.")
    # The authenticated identity is already provisioned by the auth boundary.
    ngo=create("organization_ngos.NGO",name=name.strip(),registration_number=registration_number.strip(),email=email,phone=phone,address=address)
    create("organization_ngos.NGOProfile",ngo=ngo,description=description,contact_person=contact_person,logo=storage_ref(logo) if logo else None,website=website)
    create("organization_ngos.NGOMembership",ngo=ngo,user_reference_id=actor.user_id,designation="owner",status="pending")
    for kind,ref in refs.items():
        create("organization_ngos.OrganizationDocument",ngo=ngo,document_type=kind,storage_reference=ref)
    return create("organization_approvals.RegistrationRequest",applicant_type="ngo",applicant_ngo=ngo)

@transaction.atomic
def review_ngo(actor, request_id, *, approve, trial_plan_id=None, reason=""):
    require_role(actor,"membership_admin")
    # Stable NGO row is locked before request/subscription writes.
    request=model("organization_approvals.RegistrationRequest").objects.get(pk=request_id,applicant_type="ngo")
    ngo=model("organization_ngos.NGO").objects.select_for_update().get(pk=request.applicant_ngo_id)
    request=model("organization_approvals.RegistrationRequest").objects.select_for_update().get(pk=request_id)
    if request.status!="pending" or ngo.status!="pending":
        raise ValidationError("Only pending NGO applications can be reviewed.")
    if approve:
        plan=model("subscription_licensing.SubscriptionPlan").objects.get(pk=trial_plan_id,plan_type="trial",duration=30,beneficiary_limit=5,status="active")
        if model("subscription_licensing.NGOSubscription").objects.filter(ngo=ngo,plan__plan_type="trial").exists():
            raise ValidationError("A lifetime trial has already been used.")
        required={"identity","registration"}
        verified=set(model("organization_ngos.OrganizationDocument").objects.filter(ngo=ngo,verification_status="verified").values_list("document_type",flat=True))
        if not required<=verified:
            raise ValidationError("Verify the required organization documents before approval.")
        today=timezone.localdate()
        sub=create("subscription_licensing.NGOSubscription",ngo=ngo,plan=plan,start_date=today,expiry_date=plus_months(today,1),subscription_status="active",purchased_price=plan.price,currency=plan.currency)
        create("subscription_licensing.Trial",subscription=sub,trial_start_date=today,trial_end_date=sub.expiry_date,beneficiary_limit=5)
        history(sub,actor,"trial_started","pending")
        ngo.status="active"
        model("organization_ngos.NGOMembership").objects.filter(ngo=ngo,designation="owner",status="pending").update(status="active")
        request.status="approved"
    else:
        if not reason.strip():
            raise ValidationError("Rejection requires a reason.")
        ngo.status="rejected"
        request.status="rejected"
        request.rejection_reason=reason.strip()
        model("organization_ngos.NGOMembership").objects.filter(ngo=ngo).update(status="disabled")
    ngo.save(update_fields=["status"])
    request.reviewed_by_reference_id=actor.user_id
    request.reviewed_at=timezone.now()
    request.full_clean()
    request.save()
    return request

@transaction.atomic
def verify_ngo_document(actor, ngo_id, document_id):
    require_role(actor,"membership_admin")
    ngo=model("organization_ngos.NGO").objects.select_for_update().get(pk=ngo_id,status="pending")
    doc=model("organization_ngos.OrganizationDocument").objects.select_for_update().get(pk=document_id,ngo=ngo)
    doc.verification_status="verified"
    doc.save(update_fields=["verification_status"])
    return doc

@transaction.atomic
def assign_ngo_admin(actor, ngo_id, verified_admin_id):
    require_role(actor,"membership_admin")
    if not isinstance(verified_admin_id,UUID):
        raise ValidationError("A verified administrator identity UUID is required.")
    ngo=model("organization_ngos.NGO").objects.select_for_update().get(pk=ngo_id,status="active")
    members=model("organization_ngos.NGOMembership").objects
    if members.filter(ngo=ngo,designation="admin",status="active").exists() or members.filter(ngo=ngo,user_reference_id=verified_admin_id).exists():
        raise ValidationError("Administrator or membership already exists.")
    return create("organization_ngos.NGOMembership",ngo=ngo,user_reference_id=verified_admin_id,designation="admin",status="active")

def locked_tenant(actor, ngo_id, *, admin_only=False):
    require_role(actor,* (("ngo_admin",) if admin_only else ("ngo_owner","ngo_admin")))
    ngo=model("organization_ngos.NGO").objects.select_for_update().filter(pk=ngo_id,status="active").first()
    designation="admin" if actor.role=="ngo_admin" else "owner"
    if not ngo or not model("organization_ngos.NGOMembership").objects.filter(ngo=ngo,user_reference_id=actor.user_id,designation=designation,status="active").exists():
        raise PermissionDenied("NGO membership required.")
    today=timezone.localdate()
    sub=model("subscription_licensing.NGOSubscription").objects.select_for_update().filter(ngo=ngo,subscription_status="active",start_date__lte=today,expiry_date__gt=today).first()
    if not sub:
        raise PermissionDenied("Active license required.")
    if sub.plan.plan_type=="trial" and today>=sub.start_date+timedelta(days=5):
        raise PermissionDenied("Trial full access ended; renew to make changes.")
    return ngo,sub

@transaction.atomic
def register_beneficiary(actor, ngo_id, *, full_name, cnic, address, employment_status, monthly_income, household_size, assistance_reason, docs, user_reference_id=None, date_of_birth=None, gender=None, phone=None):
    ngo,sub=locked_tenant(actor,ngo_id)
    refs=documents(docs,("identity","utility_bills","photo"),("income_proof",))
    if user_reference_id is not None and not isinstance(user_reference_id,UUID):
        raise ValidationError("Beneficiary identity must be a verified UUID.")
    if not isinstance(cnic,str):
        raise ValidationError("CNIC must contain 13 digits.")
    cnic=cnic.replace("-","").strip()
    if len(cnic)!=13 or not cnic.isascii() or not cnic.isdigit():
        raise ValidationError("CNIC must contain 13 digits.")
    if not all(isinstance(v,str) and v.strip() for v in (full_name,address,employment_status,assistance_reason)):
        raise ValidationError("Required beneficiary and eligibility fields must not be empty.")
    trial=None
    if sub.plan.plan_type=="trial":
        trial=model("subscription_licensing.Trial").objects.select_for_update().get(subscription=sub)
        if not trial.trial_start_date<=timezone.localdate()<trial.trial_end_date:
            raise PermissionDenied("Trial expired.")
        if model("subscription_licensing.TrialRegistration").objects.filter(trial=trial).count()>=trial.beneficiary_limit:
            raise ValidationError("Five-beneficiary trial limit reached.")
    elif model("beneficiary_beneficiaries.Beneficiary").objects.filter(ngo=ngo).count()>=sub.plan.beneficiary_limit:
        raise ValidationError("Configured annual capacity reached.")
    ben=create("beneficiary_beneficiaries.Beneficiary",ngo=ngo,user_reference_id=user_reference_id,full_name=full_name,cnic=cnic,address=address,date_of_birth=date_of_birth,gender=gender,phone=phone,picture_reference=refs["photo"],account_status="pending")
    application=create("beneficiary_beneficiaries.BeneficiaryApplication",beneficiary=ben,reference_number="CG-APP-"+uuid4().hex.upper(),employment_status=employment_status,monthly_income=monthly_income,household_size=household_size,assistance_reason=assistance_reason)
    for kind,ref in refs.items():
        create("beneficiary_beneficiaries.ApplicationDocument",application=application,document_type=kind,storage_reference=ref)
    if trial:
        create("subscription_licensing.TrialRegistration",trial=trial,beneficiary=ben)
    return application

@transaction.atomic
def review_beneficiary(actor, ngo_id, application_id, *, approve, reason="", verified_document_ids=()):
    # Review eligibility is permitted in trial; full access ends after five days.
    ngo,sub=locked_tenant(actor,ngo_id)
    application=model("beneficiary_beneficiaries.BeneficiaryApplication").objects.select_for_update().get(pk=application_id,beneficiary__ngo=ngo,application_status="pending")
    ben=model("beneficiary_beneficiaries.Beneficiary").objects.select_for_update().get(pk=application.beneficiary_id,ngo=ngo)
    if approve:
        docs=model("beneficiary_beneficiaries.ApplicationDocument").objects.filter(application=application)
        ids=set(verified_document_ids)
        if ids-set(docs.values_list("pk",flat=True)):
            raise PermissionDenied("Document is outside this application.")
        # The reviewing NGO operator attests that the supplied evidence was checked.
        docs.filter(pk__in=ids).update(verification_status="verified")
        if not {"identity","utility_bills","photo"}<=set(docs.filter(verification_status="verified").values_list("document_type",flat=True)):
            raise ValidationError("Verify all required documents before approval.")
        ben.account_status="active"
        ben.cnic_verified_at=timezone.now()
        application.application_status="approved"
    else:
        if not reason.strip():
            raise ValidationError("Rejection requires a reason.")
        application.application_status="rejected"
        application.rejection_reason=reason.strip()
    ben.full_clean()
    ben.save()
    application.reviewed_by_reference_id=actor.user_id
    application.reviewed_at=timezone.now()
    application.full_clean()
    application.save()
    return application

@transaction.atomic
def issue_digital_id(actor, ngo_id, beneficiary_id, *, expires_at=None):
    ngo,sub=locked_tenant(actor,ngo_id,admin_only=True)
    ben=model("beneficiary_beneficiaries.Beneficiary").objects.select_for_update().get(pk=beneficiary_id,ngo=ngo,account_status="active")
    if not ben.cnic_verified_at or not model("beneficiary_beneficiaries.BeneficiaryApplication").objects.filter(beneficiary=ben,application_status="approved").exists():
        raise ValidationError("Approved eligibility and verified CNIC are required.")
    if model("beneficiary_beneficiaries.DigitalID").objects.filter(beneficiary=ben,card_status="active").exists():
        raise ValidationError("An active Digital ID already exists.")
    return create("beneficiary_beneficiaries.DigitalID",beneficiary=ben,unique_code="CG-DID-"+uuid4().hex.upper(),card_status="active",expires_at=expires_at)


def plus_months(day, months):
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    return day.replace(year=year, month=month+1, day=min(day.day,monthrange(year,month+1)[1]))

@transaction.atomic
def activate_or_renew_annual(actor, ngo_id, annual_plan_id, *, reason):
    """Record an authorized annual license grant; not a payment confirmation."""
    require_role(actor,"membership_admin")
    if not isinstance(reason,str) or not reason.strip():
        raise ValidationError("A license change reason is required.")
    ngo=model("organization_ngos.NGO").objects.select_for_update().get(pk=ngo_id,status="active")
    plan=model("subscription_licensing.SubscriptionPlan").objects.get(pk=annual_plan_id,plan_type="annual",duration=12,status="active")
    subs=model("subscription_licensing.NGOSubscription").objects
    current=subs.select_for_update().filter(ngo=ngo,subscription_status="active").first()
    today=timezone.localdate()
    if current and current.plan_id==plan.pk and current.expiry_date>today:
        previous=current.expiry_date
        current.expiry_date=plus_months(previous,12)
        current.full_clean()
        current.save(update_fields=["expiry_date"])
        history(current,actor,f"annual_renewed: {previous} -> {current.expiry_date}; {reason.strip()}","active")
        return current
    end=plus_months(max(today,current.expiry_date if current else today),12)
    if current:
        current.subscription_status="disabled" if current.expiry_date>today else "expired"
        current.save(update_fields=["subscription_status"])
        history(current,actor,"annual_replacement: "+reason.strip(),"active")
    sub=create("subscription_licensing.NGOSubscription",ngo=ngo,plan=plan,start_date=today,expiry_date=end,subscription_status="active",purchased_price=None,currency=plan.currency)
    history(sub,actor,"annual_granted: "+reason.strip(),"pending")
    return sub

@transaction.atomic
def edit_license_expiry(actor, ngo_id, subscription_id, *, expires_on, reason):
    require_role(actor,"membership_admin")
    if type(expires_on) is not date or not isinstance(reason,str) or not reason.strip():
        raise ValidationError("A valid expiry date and reason are required.")
    ngo=model("organization_ngos.NGO").objects.select_for_update().get(pk=ngo_id)
    sub=model("subscription_licensing.NGOSubscription").objects.select_for_update().get(pk=subscription_id,ngo=ngo,subscription_status__in=["active","expired"])
    if expires_on<=sub.start_date or expires_on==sub.expiry_date:
        raise ValidationError("Expiry must be different and after the start date.")
    if sub.plan.plan_type=="trial":
        trial=model("subscription_licensing.Trial").objects.select_for_update().get(subscription=sub)
        if expires_on<=trial.trial_start_date or expires_on>plus_months(min(trial.trial_start_date,sub.start_date),1):
            raise ValidationError("Trial cannot exceed one calendar month.")
        trial.trial_end_date=expires_on
        trial.full_clean()
        trial.save(update_fields=["trial_end_date"])
    previous_date,previous_status=sub.expiry_date,sub.subscription_status
    sub.expiry_date=expires_on
    # An expired historical period must not be reactivated by an edit.
    if sub.subscription_status=="active" and expires_on<=timezone.localdate():
        sub.subscription_status="expired"
    sub.full_clean()
    sub.save(update_fields=["expiry_date","subscription_status"])
    history(sub,actor,f"expiry_changed: {previous_date} -> {expires_on}; {reason.strip()}",previous_status)
    return sub

@transaction.atomic
def submit_provider(actor, ngo_id, *, provider_type, name, contact_person, email, phone, address, subtype, docs):
    """Request a provider for this NGO, retaining the provider's typed attributes."""
    ngo,sub=locked_tenant(actor,ngo_id,admin_only=True)
    specs={
        "restaurant":("organization_restaurants.Restaurant",{"business_name","food_type"},"registration"),
        "pharmacy":("organization_pharmacies.Pharmacy",{"business_name","license_number"},"license"),
        "laboratory":("organization_labs.Laboratory",{"lab_name","license_number","lab_type"},"license"),
    }
    if provider_type not in specs:
        raise ValidationError("Unknown provider type.")
    label,fields,evidence=specs[provider_type]
    if not isinstance(subtype,dict) or set(subtype)!=fields or not all(isinstance(v,str) and v.strip() for v in subtype.values()):
        raise ValidationError("Provider subtype fields are required.")
    refs=documents(docs,("identity",evidence))
    provider=create("organization_ngos.ServiceProvider",provider_type=provider_type,name=name,contact_person=contact_person,email=email,phone=phone,address=address)
    create(label,provider=provider,**subtype)
    for kind,ref in refs.items():
        create("organization_ngos.OrganizationDocument",service_provider=provider,document_type=kind,storage_reference=ref)
    create("organization_ngos.NGOProviderAssociation",ngo=ngo,provider=provider)
    return create("organization_approvals.RegistrationRequest",requesting_ngo=ngo,applicant_type="service_provider",service_provider=provider)

@transaction.atomic
def submit_sponsor(actor, ngo_id, *, verified_sponsor_id, full_name, email, phone, sponsor_type, organization_name=None):
    """Create a pending sponsor account from an already verified auth identity."""
    ngo,sub=locked_tenant(actor,ngo_id,admin_only=True)
    if not isinstance(verified_sponsor_id,UUID):
        raise ValidationError("Verified sponsor identity required.")
    if sponsor_type=="organization" and not (organization_name and organization_name.strip()):
        raise ValidationError("Organization name is required.")
    if model("organization_sponsors.SponsorAccount").objects.filter(ngo=ngo,user_reference_id=verified_sponsor_id).exists():
        raise ValidationError("Sponsor already has an account at this NGO.")
    sponsor=create("organization_sponsors.Sponsor",full_name=full_name,email=email,phone=phone,sponsor_type=sponsor_type,organization_name=organization_name)
    create("organization_sponsors.SponsorAccount",sponsor=sponsor,ngo=ngo,user_reference_id=verified_sponsor_id,account_number="CG-SP-"+uuid4().hex.upper())
    return create("organization_approvals.RegistrationRequest",requesting_ngo=ngo,applicant_type="sponsor",sponsor=sponsor)
