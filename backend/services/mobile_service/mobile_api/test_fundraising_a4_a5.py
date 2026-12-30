"""Synthetic PostgreSQL tests for A4/A5 approval and sandbox scheduling."""
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.test import TestCase, override_settings, tag
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from mobile_api import test_fundraising_a3 as assets_fixture
from mobile_api.models import NgoAdministrator
from services.finance_service.apps.live_workflows.assets import create_assets
from services.finance_service.apps.live_workflows.models import (
    CampaignApproval, CampaignAsset, PublicationAttempt, PublicationJob,
)
from services.finance_service.apps.live_workflows.reviews import review, review_summary, manual_export
from services.finance_service.apps.live_workflows.publications import schedule, dispatch, run_due, job_summary

PROVIDER = "services.finance_service.apps.live_workflows.publications.sandbox_publish"


@override_settings(CAREGRID_INTEGRATED_ADMIN=True, CAREGRID_SHARED_CORE=False)
@tag("postgresql")
class FundraisingApprovalPublicationTests(TestCase):
    make_ngo = assets_fixture.FundraisingAssetTests.make_ngo
    need = assets_fixture.FundraisingAssetTests.need
    create = assets_fixture.FundraisingAssetTests.create

    def setUp(self):
        assets_fixture.FundraisingAssetTests.setUp(self)
        self.asset = self.create()

    def decide(self, decision="approved", **kwargs):
        values = {"asset_id": self.asset.pk, "expected_digest": self.asset.content_digest,
                  "decision": decision, "reason": ""}
        values.update(kwargs)
        return review(self.ctx, **values)

    def plan(self, approval=None, **kwargs):
        approval = approval or self.decide()
        values = {"approval_id": approval.pk, "expected_digest": self.asset.content_digest,
                  "platform": "facebook", "scheduled_for": timezone.now() + timedelta(hours=1),
                  "request_key": uuid4()}
        values.update(kwargs)
        return schedule(self.ctx, **values)

    def due(self, job):
        PublicationJob.objects.filter(pk=job.pk).update(next_attempt_at=timezone.now() - timedelta(seconds=1))

    def test_approval_exact_hash_and_idempotency(self):
        with self.assertRaises(ValidationError):
            self.decide(expected_digest="0" * 64)
        row = self.decide()
        self.assertEqual(self.decide().pk, row.pk)
        self.assertEqual(row.content_digest, self.asset.content_digest)
        self.assertTrue(review_summary(self.ctx, self.asset.pk)["approved_for_sandbox_scheduling"])
        with self.assertRaises(ValueError):
            row.save()
        with self.assertRaises(ValidationError):
            self.decide("rejected", reason="Changed mind")
        self.assertEqual(CampaignApproval.objects.count(), 1)

    def test_reject_requires_reason_and_prevents_schedule(self):
        with self.assertRaises(ValidationError):
            self.decide("rejected")
        row = self.decide("rejected", reason="Needs revision")
        with self.assertRaises(ValidationError):
            self.plan(row)
        with self.assertRaises(ValidationError):
            manual_export(self.ctx, row.pk)
        self.assertFalse(PublicationJob.objects.exists())

    def test_revision_requires_new_review(self):
        row = self.decide()
        next_asset = self.create()
        self.assertFalse(review_summary(self.ctx, self.asset.pk)["current"])
        with self.assertRaises(ValidationError):
            self.plan(row)
        with self.assertRaises(ValidationError):
            manual_export(self.ctx, row.pk)
        self.assertEqual(review_summary(self.ctx, next_asset.pk)["decision"], "pending")
        new_review = self.decide(asset_id=next_asset.pk, expected_digest=next_asset.content_digest)
        self.assertNotEqual(row.pk, new_review.pk)

    def test_tamper_rejected(self):
        row = self.decide()
        CampaignAsset.objects.filter(pk=self.asset.pk).update(payload={})
        with self.assertRaises(ValidationError):
            self.plan(row)
        self.assertFalse(review_summary(self.ctx, self.asset.pk)["approved_for_sandbox_scheduling"])

    def test_foreign_and_unauthorized_review(self):
        with self.assertRaises(NotFound):
            review(self.foreign, asset_id=self.asset.pk, expected_digest=self.asset.content_digest, decision="approved")
        NgoAdministrator.objects.filter(ngo=self.ctx.ngo, user=self.ctx.user).delete()
        with self.assertRaises(PermissionDenied):
            self.decide()

    def test_schedule_retry_key_platform_and_export(self):
        row = self.decide()
        when = timezone.now() + timedelta(hours=1)
        key = uuid4()
        job = self.plan(row, scheduled_for=when, request_key=key)
        self.assertEqual(self.plan(row, scheduled_for=when, request_key=key).pk, job.pk)
        with self.assertRaises(ValidationError):
            self.plan(row, scheduled_for=when, request_key=key, platform="instagram")
        with self.assertRaises(ValidationError):
            self.plan(row, scheduled_for=when)
        with self.assertRaises(ValidationError):
            self.plan(row, platform="not_supported")
        with self.assertRaises(ValidationError):
            self.plan(row, platform="tiktok", scheduled_for="2030-01-01T10:00:00")
        export = manual_export(self.ctx, row.pk)
        self.assertEqual(export["payload"], self.asset.payload)
        self.assertFalse(export["live_publication_authorized"])

    def test_due_job_simulation_and_no_duplicate(self):
        job = self.plan()
        self.assertEqual(run_due(), [])
        self.due(job)
        self.assertEqual(run_due(), [(job.pk, "simulated")])
        self.assertEqual(dispatch(job.pk), "simulated")
        self.assertEqual(PublicationAttempt.objects.filter(job=job).count(), 1)
        result = job_summary(self.ctx, job.pk)
        self.assertFalse(result["live_publication"])
        self.assertTrue(result["receipt_id"].startswith("sandbox:"))

    def test_retry_then_simulate(self):
        job = self.plan()
        self.due(job)
        with patch(PROVIDER, side_effect=TimeoutError("synthetic timeout")):
            self.assertEqual(dispatch(job.pk), "retry")
        job.refresh_from_db()
        self.assertEqual(job.attempts, 1)
        self.assertGreater(job.next_attempt_at, timezone.now())
        self.assertEqual(run_due(), [])
        self.due(job)
        self.assertEqual(dispatch(job.pk), "simulated")
        self.assertEqual(list(job.attempt_log.values_list("outcome", flat=True)), ["retry", "simulated"])

    def test_transient_failure_retry_limit(self):
        job = self.plan()
        with patch(PROVIDER, side_effect=TimeoutError):
            for expected in ("retry", "retry", "failed"):
                self.due(job)
                self.assertEqual(dispatch(job.pk), expected)
        self.assertEqual(job.attempt_log.count(), 3)
        self.assertEqual(dispatch(job.pk), "failed")

    def test_version_change_blocks_queued_job(self):
        job = self.plan()
        self.create()
        self.due(job)
        with patch(PROVIDER) as provider:
            self.assertEqual(dispatch(job.pk), "blocked")
            provider.assert_not_called()

    def test_revoked_officer_blocks_queued_job(self):
        job = self.plan()
        NgoAdministrator.objects.filter(ngo=self.ctx.ngo, user=self.ctx.user).delete()
        self.due(job)
        with patch(PROVIDER) as provider:
            self.assertEqual(dispatch(job.pk), "blocked")
            provider.assert_not_called()

    def test_job_foreign_tenant(self):
        row = self.decide()
        job = self.plan(row)
        with self.assertRaises(NotFound):
            job_summary(self.foreign, job.pk)
        with self.assertRaises(NotFound):
            schedule(self.foreign, approval_id=row.pk, expected_digest=self.asset.content_digest,
                     platform="instagram", scheduled_for=timezone.now()+timedelta(hours=1), request_key=uuid4())

    def test_api_review_and_schedule(self):
        from rest_framework.test import APIRequestFactory, force_authenticate
        from mobile_api.fundraising_review_api import CampaignReviewAPI, SchedulePublicationAPI, PublicationStatusAPI
        factory = APIRequestFactory()
        def authenticated(request, ctx):
            request.session = {"cg_membership_version": ctx.ngo.membership_access_version}
            force_authenticate(request, user=ctx.user)
            return request
        req = authenticated(factory.post("/review/", {"expected_digest": self.asset.content_digest,
            "decision": "approved"}, format="json"), self.ctx)
        response = CampaignReviewAPI.as_view()(req, asset_id=self.asset.pk)
        self.assertEqual(response.status_code, 200, response.data)
        approval_id = response.data["approval_id"]
        req = authenticated(factory.post("/schedule/", {"expected_digest": self.asset.content_digest,
            "platform": "instagram", "scheduled_for": (timezone.now()+timedelta(hours=1)).isoformat(),
            "request_key": str(uuid4())}, format="json"), self.ctx)
        response = SchedulePublicationAPI.as_view()(req, approval_id=approval_id)
        self.assertEqual(response.status_code, 200, response.data)
        job_id = response.data["id"]
        req = authenticated(factory.get("/job/"), self.foreign)
        response = PublicationStatusAPI.as_view()(req, job_id=job_id)
        self.assertEqual(response.status_code, 404, response.data)
