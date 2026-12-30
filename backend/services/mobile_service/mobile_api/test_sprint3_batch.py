"""Synthetic PostgreSQL verification; use the batch runner's isolated test DB."""
from datetime import timedelta, datetime, time
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4
import random, json
from django.contrib.auth import get_user_model
from django.db import connection, close_old_connections
from django.core.exceptions import ValidationError as DjangoError, PermissionDenied
from django.test import TransactionTestCase, SimpleTestCase, tag
from django.utils import timezone
from rest_framework.exceptions import ValidationError as APIError
from mobile_api.models import RegistrationApplication as App, RegistrationDocument, Beneficiary, EligibilityReview, FoodNeed, NgoAdministrator
from mobile_api.registration import REQUIRED
from mobile_api.eligibility import cases, LOCAL, today
from mobile_api.workflow_common import Context
from mobile_api.welfare import allowance, discount, quote, authorize_budget, usage
from services.food_service.apps.live_workflows.models import FoodListing, CollectionRequest, FoodCollectionLot, FoodAllocation, FoodHandover, ShelterDestination, FoodStockEvent
from services.food_service.apps.live_workflows.optimizer import plan
from services.food_service.apps.live_workflows.optimizer_evaluation import evaluate, exhaustive, metrics, objective
from services.food_service.apps.live_workflows.distribution import preview, commit_plan
from services.food_service.apps.live_workflows.manual_allocation import assign
from services.food_service.apps.live_workflows.reconciliation import report
from services.food_service.apps.live_workflows import distribution
from services.food_service.apps.live_workflows.workflows import perform as food_action
from services.finance_service.apps.live_workflows.models import PersonalSubsidyRate, MonthlySubsidyBudget
from services.lab_service.apps.live_workflows.models import LabTest, Booking
from services.lab_service.apps.live_workflows.workflows import perform as lab_action
from services.pharmacy_service.apps.live_workflows.models import Prescription
from services.pharmacy_service.apps.live_workflows.workflows import perform as med_action
from services.admin_service.apps.live_workflows.models import WorkflowAudit
from services.notification_service.apps.live_workflows.models import Notice

D=Decimal

class OptimizerEvidence(SimpleTestCase):
    def test_s3_t07_and_oracle(self):
        b=[(1,3,16),(2,3,13)]
        d=[(1,3,12,False),(2,3,14,False)]
        self.assertEqual(plan(b,d),{(2,1):3,(1,2):3})
        evidence=evaluate(b,d)
        self.assertEqual(evidence["optimizer"]["portions"],6)
        self.assertEqual(evidence["baseline"]["portions"],3)
        self.assertEqual(plan([(1,3,13)],[(1,3,13,False)]),{})
        rng=random.Random(20261229)
        for _ in range(75):
            b=[(i,rng.randint(1,3),rng.randint(1,4)) for i in range(3)]
            d=[(i,rng.randint(1,3),rng.randint(0,4),bool(rng.randrange(2))) for i in range(3)]
            self.assertEqual(objective(metrics(b,d,plan(b,d))),exhaustive(b,d))
        big_b=[(i,50,10+i%7) for i in range(60)]
        big_d=[(i,30,i%12,bool(i%3)) for i in range(150)]
        print("S3-T07",json.dumps(evidence),flush=True)
        print("60x150 benchmark",json.dumps(evaluate(big_b,big_d)),flush=True)
        print("75 exhaustive small-case checks passed",flush=True)

@tag("postgresql")
class DatabaseEvidence(TransactionTestCase):
    def setUp(self):
        self.assertEqual(connection.vendor,"postgresql")
        self.day=today()
        # Readiness uses today's local date; expiry may be tomorrow.
        self.ready=datetime.combine(self.day,time(0,0),LOCAL)
        self.end=timezone.now()+timedelta(hours=6)
        self.officer=self.user("ngo")
        self.ngo=App.objects.create(user=self.officer,role="ngo",full_name="Test NGO",phone="03000000000",address="Fixture",status="approved",
            membership_plan="annual",membership_started_on=self.day,membership_expires_on=self.day+timedelta(days=90))
        NgoAdministrator.objects.create(ngo=self.ngo,user=self.officer,created_by=self.officer)
        self.ctx=Context(self.officer,"ngo",self.ngo,True)
        self.restaurant=self.user("rest")
        self.rest_ctx=Context(self.restaurant,"restaurant",self.ngo,True)
        self.b,self.need=self.person("one",6)
        self.bctx=Context(self.b.user,"beneficiary",self.ngo,True)

    def user(self,label):
        return get_user_model().objects.create_user(username=label+"_"+uuid4().hex[:12])

    def person(self,label,qty):
        u=self.user(label)
        cnic=str(1000000000000+u.pk)
        app=App.objects.create(user=u,role="beneficiary",requested_ngo=self.ngo,status="approved",full_name="Test beneficiary",phone="03000000000",address="Fixture",cnic=cnic)
        p=Beneficiary.objects.create(user=u,ngo_reference=str(self.ngo.pk),ngo_name="Test NGO",full_name=app.full_name,cnic=cnic,address=app.address,
            account_status="active",digital_id="TEST-"+uuid4().hex,card_status="active",issued_at=self.day,expires_at=self.day+timedelta(days=30),monthly_limit=D("3000"))
        for kind in REQUIRED["beneficiary"]:
            RegistrationDocument.objects.create(application=app,kind=kind,filename="fixture",content_type="text/plain",content=b"synthetic")
        case=cases(self.ngo,[p])[p.pk]
        self.assertFalse(case.issues,case.issues)
        EligibilityReview.objects.create(beneficiary=p,ngo=self.ngo,reviewer=self.officer,decision="confirmed",basis="interview",policy="TEST",message="Verified fixture",
            valid_through=self.day+timedelta(days=5),evidence_version=case.fingerprint)
        self.assertTrue(cases(self.ngo,[p])[p.pk].eligible)
        need=FoodNeed.objects.create(ngo=self.ngo,beneficiary=p,day=self.day,portions=qty,ready_at=self.ready,recorded_by=self.officer)
        return p,need

    def listing(self,qty):
        return FoodListing.objects.create(ngo=self.ngo,restaurant=self.restaurant,title="Synthetic portions",quantity=qty,unit="portions",pickup_address="Fixture",expires_at=self.end,status="available")

    def action(self,ctx,action,listing,**values):
        return food_action(ctx,action,listing.pk,values,{})

    def lot(self,quantity):
        listing=self.listing(quantity)
        r=self.action(self.ctx,"request",listing,quantity=quantity,request_key=str(uuid4()))
        self.action(self.rest_ctx,"approve",listing,request_id=r.pk,approved_quantity=quantity)
        self.action(self.ctx,"collect",listing,request_id=r.pk,collected_quantity=quantity)
        return FoodCollectionLot.objects.get(collection_request=r)

    def race(self,callback_a,callback_b):
        self.assertFalse(connection.in_atomic_block)
        barrier=Barrier(2)
        def worker(cb):
            close_old_connections()
            try:
                with connection.cursor() as c:
                    c.execute("SET lock_timeout TO '15s'")
                    c.execute("SELECT pg_backend_pid()")
                    pid=c.fetchone()[0]
                barrier.wait(timeout=15)
                try:
                    cb()
                    return ("ok",pid)
                except (DjangoError,APIError):
                    return ("denied",pid)
            finally:
                connection.close()
        with ThreadPoolExecutor(max_workers=2) as pool:
            a=pool.submit(worker,callback_a); b=pool.submit(worker,callback_b)
            result=[a.result(timeout=45),b.result(timeout=45)]
        self.assertEqual(sorted(r[0] for r in result),["denied","ok"])
        self.assertNotEqual(result[0][1],result[1][1])
        return result

    def test_s3_t04_and_confirmation(self):
        listing=self.listing(30)
        a=self.action(self.ctx,"request",listing,quantity=20,request_key=str(uuid4()))
        b=self.action(self.ctx,"request",listing,quantity=20,request_key=str(uuid4()))
        results=self.race(lambda:self.action(self.rest_ctx,"approve",listing,request_id=a.pk,approved_quantity=20),
                          lambda:self.action(self.rest_ctx,"approve",listing,request_id=b.pk,approved_quantity=20))
        self.assertEqual(FoodStockEvent.objects.filter(collection_request__listing=listing,kind="reserved").count(),1)
        winner=listing.collection_requests.get(status="approved")
        for _ in range(2): self.action(self.ctx,"cancel_request",listing,request_id=winner.pk,reason="Test cancellation")
        self.assertEqual(winner.stock_events.filter(kind="released").count(),1)
        print("S3-T04 race",results,flush=True)
        lot=self.lot(6)
        token=preview(self.ngo)["token"]
        with self.assertRaises(PermissionDenied):
            commit_plan(Context(self.b.user,"beneficiary",self.ngo,True),token)
        before=(FoodAllocation.objects.count(),WorkflowAudit.objects.count(),Notice.objects.count())
        with patch.object(distribution,"notice",side_effect=RuntimeError("interrupted")):
            with self.assertRaises(RuntimeError): commit_plan(self.ctx,token)
        self.assertEqual(before,(FoodAllocation.objects.count(),WorkflowAudit.objects.count(),Notice.objects.count()))
        self.need.portions=5; self.need.save()
        with self.assertRaises(DjangoError): commit_plan(self.ctx,token)
        token=preview(self.ngo)["token"]
        results=self.race(lambda:commit_plan(self.ctx,token),lambda:commit_plan(self.ctx,token))
        self.assertEqual(list(lot.allocations.values_list("quantity",flat=True)),[5])
        print("S3-T07 concurrent confirmation",results,flush=True)

    def test_manual_reconciliation(self):
        lot=self.lot(18)
        listing=lot.collection_request.listing
        p2,n2=self.person("two",15)
        self.need.portions=2; self.need.save()
        allocation=assign(self.ctx,listing.pk,lot.pk,p2.pk,15)
        assign(self.ctx,listing.pk,lot.pk,self.b.pk,2)
        with self.assertRaises(APIError): assign(self.ctx,listing.pk,lot.pk,self.b.pk,1)
        FoodHandover.objects.create(collection_lot=lot,allocation=allocation,officer=self.officer,
            quantity=15,receipt_key=uuid4(),delivered_at=timezone.now())
        row=report(self.ctx)["rows"][0]
        self.assertTrue(row["consistent"],row)
        self.assertEqual((row["collected"],row["delivered"],row["assigned_undelivered"],row["available"],row["closed_unused"]),(18,15,2,1,0))
        print("Reconciliation evidence",json.dumps(row,default=str),flush=True)
        # Corrupted records must surface rather than be silently clamped.
        FoodAllocation.objects.create(listing=listing,collection_lot=lot,food_need=self.need,
            beneficiary=self.b.user,quantity=2,assigned_by=self.officer)
        self.assertFalse(report(self.ctx)["rows"][0]["consistent"])

    def test_finance_competing_reservations(self):
        month=self.day.replace(day=1)
        second,_=self.person("competing",6)
        second_ctx=Context(second.user,"beneficiary",self.ngo,True)
        lab=self.user("lab")
        App.objects.create(user=lab,role="lab",requested_ngo=self.ngo,status="approved",full_name="Lab",phone="03000000000",address="Fixture")
        for person in (self.b,second):
            PersonalSubsidyRate.objects.create(ngo=self.ngo,beneficiary=person,percentage=D("50"),effective_from=timezone.now()-timedelta(days=1),reason="Synthetic rate",recorded_by=self.officer)
        authorize_budget(self.ctx,month,D("3000"))
        slot=LabTest.objects.create(lab=lab,ngo=self.ngo,name="Competing requests",price=D("10000"),starts_at=self.end,capacity=3)
        result=self.race(lambda:lab_action(self.bctx,"book",slot.pk,{"expected_due":"7000"},{}),
                         lambda:lab_action(second_ctx,"book",slot.pk,{"expected_due":"7000"},{}))
        self.assertEqual(usage(self.ngo,month),D("3000"))
        self.assertEqual(Booking.objects.filter(ngo=self.ngo,status="requested").count(),1)
        print("Concurrent shared funds reservation",result,flush=True)

    def test_s3_t10_shared_finance(self):
        month=self.day.replace(day=1)
        lab=self.user("lab"); pharmacy=self.user("pharmacy")
        for user,role in ((lab,"lab"),(pharmacy,"pharmacy")):
            App.objects.create(user=user,role=role,requested_ngo=self.ngo,status="approved",full_name=role,phone="03000000000",address="Fixture")
        provider=Context(lab,"lab",self.ngo,True)
        chemist=Context(pharmacy,"pharmacy",self.ngo,True)
        rate=PersonalSubsidyRate.objects.create(ngo=self.ngo,beneficiary=self.b,percentage=D("50"),effective_from=timezone.now()-timedelta(days=1),reason="Synthetic rate",recorded_by=self.officer)
        authorize_budget(self.ctx,month,D("4000"))
        slot=LabTest.objects.create(lab=lab,ngo=self.ngo,name="Synthetic test",price=D("10000"),starts_at=self.end,capacity=3)
        key=str(uuid4())
        lab_action(self.bctx,"book",slot.pk,{"request_key":key,"expected_due":"7000"},{})
        lab_action(self.bctx,"book",slot.pk,{"request_key":key,"expected_due":"7000"},{})
        booking=Booking.objects.get(request_key=key)
        self.assertEqual(booking.subsidy,D("3000"))
        self.assertEqual(booking.subsidy_rate_id,rate.pk)
        self.assertEqual(allowance(self.b,self.ngo)["balance"],D("0"))
        self.assertEqual(allowance(self.b,self.ngo)["funds"],D("1000"))
        prescription=Prescription.objects.create(beneficiary=self.b.user,pharmacy=pharmacy,ngo=self.ngo,document=b"fictional",document_type="text/plain")
        med_action(chemist,"review",prescription.pk,{"quoted_amount":"500","pharmacy_note":"Synthetic review"},{})
        prescription.refresh_from_db()
        self.assertEqual(prescription.subsidy,D("0"))
        for _ in range(2): lab_action(self.bctx,"cancel",booking.pk,{}, {})
        booking.refresh_from_db()
        self.assertIsNotNone(booking.subsidy_released_at)
        self.assertEqual(booking.subsidy,D("3000"))
        self.assertEqual(allowance(self.b,self.ngo)["balance"],D("3000"))
        self.assertEqual(usage(self.ngo,month),D("0"))
        self.assertEqual(WorkflowAudit.objects.filter(action="lab.cancel",record=str(booking.pk)).count(),1)
        authorize_budget(self.ctx,month,D("800"))
        self.assertEqual(discount(allowance(self.b,self.ngo),D("10000"),"lab"),D("800"))
        self.assertEqual(quote(allowance(self.b,self.ngo),D("0"),"food")["due"],D("0"))
        before=usage(self.ngo,month)
        self.lot(2)
        self.assertEqual(usage(self.ngo,month),before)
        rate.effective_until=timezone.now(); rate.save()
        PersonalSubsidyRate.objects.create(ngo=self.ngo,beneficiary=self.b,percentage=D("100"),effective_from=rate.effective_until,reason="Updated",recorded_by=self.officer)
        self.assertEqual(discount(allowance(self.b,self.ngo),D("500"),"lab"),D("500"))
        self.assertEqual(booking.subsidy_rate_percent,D("50"))
        with self.assertRaises(APIError): med_action(chemist,"dispense",prescription.pk,{"pharmacy_note":"Changed rate"},{})
        med_action(self.bctx,"cancel",prescription.pk,{}, {})
        med_action(self.bctx,"cancel",prescription.pk,{}, {})
        self.assertEqual(usage(self.ngo,month),D("0"))
        # Explicit 0 percent retains a real rate version.
        current=PersonalSubsidyRate.objects.get(ngo=self.ngo,beneficiary=self.b,effective_until__isnull=True)
        current.effective_until=timezone.now(); current.save()
        PersonalSubsidyRate.objects.create(ngo=self.ngo,beneficiary=self.b,percentage=D("0"),effective_from=current.effective_until,reason="Zero",recorded_by=self.officer)
        self.assertEqual(discount(allowance(self.b,self.ngo),D("10000"),"lab"),D("0"))
        print("S3-T10: 3000 capped, 7000 due, release once; 800 fund cap; 0/100 rates; donated food no debit",flush=True)
