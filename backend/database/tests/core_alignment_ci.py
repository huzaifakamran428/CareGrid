"""Disposable PostgreSQL integration check for authoritative Sprint 2 writes."""
from uuid import uuid4
from django.apps import apps
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction
from services.organization_service.apps.ngos import domain
from datetime import timedelta
from django.utils import timezone

with connection.cursor() as c:
    c.execute("SELECT current_database()")
    assert c.fetchone()[0]=="caregrid_core_ci", "Disposable CI database only"

def reject(fn, expected):
    try:
        fn()
    except expected:
        return
    raise AssertionError("Expected rejection")

with transaction.atomic():
    member=domain.Actor(uuid4(),"membership_admin")
    owner=domain.Actor(uuid4(),"ngo_owner")
    admin=domain.Actor(uuid4(),"ngo_admin")
    stranger=domain.Actor(uuid4(),"ngo_admin")
    plan=domain.create("subscription_licensing.SubscriptionPlan",plan_name="CI trial",plan_type="trial",duration=30,price=0,beneficiary_limit=5)
    request=domain.submit_ngo(owner,name="CI NGO",registration_number=str(uuid4()),email="ngo@example.invalid",phone="03000000000",address="Synthetic",description="Synthetic",contact_person="CI owner",docs={"identity":"private/identity","registration":"private/registration"})
    ngo=request.applicant_ngo
    reject(lambda:domain.review_ngo(member,request.pk,approve=True,trial_plan_id=plan.pk),ValidationError)
    for doc in apps.get_model("organization_ngos.OrganizationDocument").objects.filter(ngo=ngo):
        domain.verify_ngo_document(member,ngo.pk,doc.pk)
    domain.review_ngo(member,request.pk,approve=True,trial_plan_id=plan.pk)
    domain.assign_ngo_admin(member,ngo.pk,admin.user_id)
    sub=apps.get_model("subscription_licensing.NGOSubscription").objects.get(ngo=ngo)
    assert sub.expiry_date==domain.plus_months(sub.start_date,1)
    def register(i,actor=owner):
        return domain.register_beneficiary(actor,ngo.pk,full_name=f"CI Beneficiary {i}",cnic=f"{i:013d}",address="Synthetic",employment_status="unemployed",monthly_income=0,household_size=2,assistance_reason="Synthetic",docs={"identity":"private/id","utility_bills":"private/bills","photo":"private/photo"})
    reject(lambda:register(99,stranger),PermissionDenied)
    applications=[register(i) for i in range(1,6)]
    reject(lambda:register(6),ValidationError)
    assert apps.get_model("subscription_licensing.TrialRegistration").objects.filter(trial__subscription=sub).count()==5
    first=applications[0]
    reject(lambda:domain.review_beneficiary(owner,ngo.pk,first.pk,approve=True),ValidationError)
    ids=list(apps.get_model("beneficiary_beneficiaries.ApplicationDocument").objects.filter(application=first).values_list("pk",flat=True))
    domain.review_beneficiary(owner,ngo.pk,first.pk,approve=True,verified_document_ids=ids)
    from unittest.mock import patch
    with patch('services.organization_service.apps.ngos.domain.timezone.localdate',return_value=sub.start_date+timedelta(days=5)):
        reject(lambda:domain.issue_digital_id(admin,ngo.pk,first.beneficiary_id),PermissionDenied)
    reject(lambda:domain.edit_license_expiry(member,ngo.pk,sub.pk,expires_on=domain.plus_months(sub.start_date,1)+timedelta(days=1),reason="Invalid"),ValidationError)
    annual=domain.create("subscription_licensing.SubscriptionPlan",plan_name="CI annual",plan_type="annual",duration=12,price=0,beneficiary_limit=100)
    annual_sub=domain.activate_or_renew_annual(member,ngo.pk,annual.pk,reason="Synthetic approval")
    old_end=annual_sub.expiry_date
    annual_sub=domain.activate_or_renew_annual(member,ngo.pk,annual.pk,reason="Synthetic renewal")
    assert annual_sub.expiry_date==domain.plus_months(old_end,12)
    annual_sub=domain.edit_license_expiry(member,ngo.pk,annual_sub.pk,expires_on=timezone.localdate()+timedelta(days=30),reason="Synthetic correction")
    assert annual_sub.expiry_date==timezone.localdate()+timedelta(days=30)
    provider_request=domain.submit_provider(admin,ngo.pk,provider_type="pharmacy",name="CI Pharmacy",contact_person="CI",email="pharmacy@example.invalid",phone="03000000000",address="Synthetic",subtype={"business_name":"CI Pharmacy","license_number":"CI-123"},docs={"identity":"private/identity","license":"private/license"})
    assert apps.get_model("organization_pharmacies.Pharmacy").objects.get(provider=provider_request.service_provider).license_number=="CI-123"
    assert apps.get_model("organization_ngos.NGOProviderAssociation").objects.filter(ngo=ngo,provider=provider_request.service_provider).exists()
    sponsor_request=domain.submit_sponsor(admin,ngo.pk,verified_sponsor_id=uuid4(),full_name="CI Sponsor",email="sponsor@example.invalid",phone="03000000000",sponsor_type="individual")
    assert apps.get_model("organization_sponsors.SponsorAccount").objects.filter(ngo=ngo,sponsor=sponsor_request.sponsor).exists()
    reject(lambda:domain.submit_sponsor(stranger,ngo.pk,verified_sponsor_id=uuid4(),full_name="Other",email="other@example.invalid",phone="03000000000",sponsor_type="individual"),PermissionDenied)
    reject(lambda:domain.issue_digital_id(owner,ngo.pk,first.beneficiary_id),PermissionDenied)
    card=domain.issue_digital_id(admin,ngo.pk,first.beneficiary_id)
    assert card.beneficiary_id==first.beneficiary_id
    reject(lambda:domain.issue_digital_id(admin,ngo.pk,first.beneficiary_id),ValidationError)
    transaction.set_rollback(True)
print("PASS authoritative NGO approval, membership, trial quota, eligibility, tenant isolation and Digital ID")
