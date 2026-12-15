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
    plan=domain.create("subscription_licensing.SubscriptionPlan",plan_name="CI trial",plan_type="trial",duration=5,price=0,beneficiary_limit=5)
    request=domain.submit_ngo(owner,name="CI NGO",registration_number=str(uuid4()),email="ngo@example.invalid",phone="03000000000",address="Synthetic",description="Synthetic",contact_person="CI owner",docs={"identity":"private/identity","registration":"private/registration"})
    ngo=request.applicant_ngo
    reject(lambda:domain.review_ngo(member,request.pk,approve=True,trial_plan_id=plan.pk),ValidationError)
    for doc in apps.get_model("organization_ngos.OrganizationDocument").objects.filter(ngo=ngo):
        domain.verify_ngo_document(member,ngo.pk,doc.pk)
    domain.review_ngo(member,request.pk,approve=True,trial_plan_id=plan.pk)
    domain.assign_ngo_admin(member,ngo.pk,admin.user_id)
    sub=apps.get_model("subscription_licensing.NGOSubscription").objects.get(ngo=ngo)
    assert sub.expiry_date-sub.start_date==timedelta(days=5)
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
    reject(lambda:domain.issue_digital_id(admin,ngo.pk,first.beneficiary_id),PermissionDenied)
    # Simulate an approved annual subscription fixture, not a payment.
    annual=domain.create("subscription_licensing.SubscriptionPlan",plan_name="CI annual",plan_type="annual",duration=12,price=0,beneficiary_limit=100)
    sub.subscription_status="disabled"
    sub.save(update_fields=["subscription_status"])
    domain.create("subscription_licensing.NGOSubscription",ngo=ngo,plan=annual,start_date=timezone.localdate(),expiry_date=timezone.localdate()+timedelta(days=365),subscription_status="active")
    reject(lambda:domain.issue_digital_id(owner,ngo.pk,first.beneficiary_id),PermissionDenied)
    card=domain.issue_digital_id(admin,ngo.pk,first.beneficiary_id)
    assert card.beneficiary_id==first.beneficiary_id
    reject(lambda:domain.issue_digital_id(admin,ngo.pk,first.beneficiary_id),ValidationError)
    transaction.set_rollback(True)
print("PASS authoritative NGO approval, membership, trial quota, eligibility, tenant isolation and Digital ID")
