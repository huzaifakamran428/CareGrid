"""Synthetic PostgreSQL integration tests. No live provider or social calls."""
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.db import OperationalError, transaction
from django.test import TestCase, override_settings, tag
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from mobile_api import test_fundraising_a1 as fixture
from mobile_api.test_fundraising_agent import fake_render
from mobile_api.models import NgoAdministrator
from mobile_api.welfare import authorize_budget
from ai_services.fundraising_service.contracts import mock_draft
from services.finance_service.apps.live_workflows.models import (
    FundraisingAgentRun, FundraisingCampaign, CampaignAsset, CampaignApproval,
    PublicationJob, VideoSocialPublication,
)
from .models import AgentTenantConfig, AgentTask, AgentDecisionLog
from . import supervisor as svc


@override_settings(CAREGRID_INTEGRATED_ADMIN=True, CAREGRID_SHARED_CORE=False, CAREGRID_PORTAL_POSTGRES=True)
@tag("postgresql")
class SupervisorTests(TestCase):
    make_ngo = fixture.FundraisingFoundationTests.make_ngo
    need = fixture.FundraisingFoundationTests.need

    def setUp(self):
        fixture.FundraisingFoundationTests.setUp(self)
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(patch.stopall)
        patch("services.finance_service.apps.live_workflows.agent.private_root", return_value=Path(self.temp.name)).start()
        patch("services.finance_service.apps.live_workflows.campaigns.request_draft", side_effect=mock_draft).start()
        patch("services.finance_service.apps.live_workflows.agent.render_bundle", side_effect=fake_render).start()

    def enable(self, ctx=None):
        ctx = ctx or self.ctx
        return svc.enable(ctx.ngo.pk, ctx.user.pk)

    def seed(self, budget="20000.00"):
        authorize_budget(self.ctx, self.month, Decimal(budget))
        self.need()

    def scan(self):
        svc.schedule_due()
        claim = svc.claim_next()
        self.assertIsNotNone(claim)
        return svc.process(claim)

    def repeat(self):
        AgentTenantConfig.objects.filter(ngo=self.ctx.ngo).update(next_scan_at=timezone.now())
        return self.scan()

    def test_multi_ngo_independent_scans_and_no_publication(self):
        self.enable()
        self.enable(self.foreign)
        self.seed()
        self.assertEqual(svc.schedule_due(), 2)
        results = [svc.process(svc.claim_next()), svc.process(svc.claim_next())]
        self.assertEqual({r["ngo_id"]: r["stage"] for r in results}, {
            str(self.ctx.ngo.pk): "awaiting_review",
            str(self.foreign.ngo.pk): "missing_verified_inputs",
        })
        self.assertEqual(FundraisingAgentRun.objects.count(), 1)
        self.assertEqual(FundraisingCampaign.objects.count(), 1)
        self.assertEqual(CampaignAsset.objects.count(), 1)
        self.assertEqual(self.repeat()["stage"], "awaiting_review")
        self.assertEqual(FundraisingAgentRun.objects.count(), 1)
        self.assertFalse(CampaignApproval.objects.exists())
        self.assertFalse(PublicationJob.objects.exists())
        self.assertFalse(VideoSocialPublication.objects.exists())

    def test_zero_gap(self):
        self.enable()
        self.seed("30000.00")
        self.assertEqual(self.scan()["stage"], "no_current_positive_gap")
        self.assertFalse(FundraisingAgentRun.objects.exists())

    def test_one_active_job_and_expired_lease_recovery(self):
        config = self.enable()
        self.assertEqual(svc.schedule_due(), 1)
        AgentTenantConfig.objects.filter(pk=config.pk).update(next_scan_at=timezone.now())
        self.assertEqual(svc.schedule_due(), 0)
        first = svc.claim_next()
        self.assertIsNone(svc.claim_next())
        AgentTask.objects.filter(pk=first.task_id).update(lease_until=timezone.now()-timedelta(seconds=1))
        second = svc.claim_next()
        self.assertEqual(first.task_id, second.task_id)
        self.assertNotEqual(first.lease, second.lease)
        self.assertFalse(svc.finish(first, {"stage": "failed"}))
        self.assertEqual(svc.process(second)["stage"], "missing_verified_inputs")
        self.assertTrue(AgentDecisionLog.objects.filter(config=config, code="lease_recovered").exists())

    def test_finance_save_wakes_only_configured_ngo_and_rolls_back(self):
        config = self.enable()
        foreign = self.enable(self.foreign)
        later = timezone.now()+timedelta(minutes=30)
        AgentTenantConfig.objects.filter(pk__in=[config.pk, foreign.pk]).update(next_scan_at=later)
        try:
            with transaction.atomic():
                authorize_budget(self.ctx, self.month, Decimal("20000.00"))
                raise RuntimeError("fixture rollback")
        except RuntimeError:
            pass
        config.refresh_from_db()
        self.assertEqual(config.next_scan_at, later)
        self.seed()
        config.refresh_from_db()
        foreign.refresh_from_db()
        self.assertLessEqual(config.next_scan_at, timezone.now())
        self.assertEqual(foreign.next_scan_at, later)
        self.assertTrue(AgentDecisionLog.objects.filter(config=config, code="verified_input_changed").exists())

    def test_pause_cancels_queued_task_and_blocks_running_claim(self):
        config = self.enable()
        svc.schedule_due()
        svc.disable(self.ctx.ngo.pk)
        self.assertEqual(AgentTask.objects.get(config=config).state, "cancelled")
        self.enable()
        svc.schedule_due()
        claim = svc.claim_next()
        svc.disable(self.ctx.ngo.pk)
        result = svc.process(claim)
        self.assertEqual(result["stage"], "obsolete_task")
        self.assertEqual(AgentTask.objects.get(pk=claim.task_id).state, "cancelled")
        self.assertFalse(FundraisingAgentRun.objects.exists())

    def test_foreign_and_revoked_officer(self):
        with self.assertRaises(PermissionDenied):
            svc.enable(self.ctx.ngo.pk, self.foreign.user.pk)
        self.enable()
        self.seed()
        svc.schedule_due()
        claim = svc.claim_next()
        NgoAdministrator.objects.filter(ngo=self.ctx.ngo, user=self.ctx.user).delete()
        result = svc.process(claim)
        self.assertEqual(result["stage"], "authorization_blocked")
        self.assertFalse(FundraisingAgentRun.objects.exists())

    def test_unknown_remote_draft_outcome_needs_operator(self):
        self.enable()
        self.seed()
        with patch("services.finance_service.apps.live_workflows.campaigns.request_draft", side_effect=RuntimeError):
            self.assertEqual(self.scan()["stage"], "failed")
        self.assertEqual(self.repeat()["stage"], "retry_requires_operator")
        self.assertEqual(FundraisingAgentRun.objects.get().attempts, 1)
        self.assertFalse(FundraisingCampaign.objects.exists())

    def test_local_checkpoint_auto_resume_reuses_assets(self):
        self.enable()
        self.seed()
        with patch("services.finance_service.apps.live_workflows.agent.render_bundle", side_effect=RuntimeError):
            self.assertEqual(self.scan()["stage"], "failed")
        self.assertEqual(FundraisingAgentRun.objects.get().stage, "assets_ready")
        self.assertEqual(self.repeat()["stage"], "awaiting_review")
        self.assertEqual(FundraisingCampaign.objects.count(), 1)
        self.assertEqual(CampaignAsset.objects.count(), 1)

    def test_database_retry_bounded(self):
        self.enable()
        svc.schedule_due()
        for expected_attempt in (1, 2, 3):
            claim = svc.claim_next()
            with patch.object(svc, "execute_scan", side_effect=OperationalError):
                svc.process(claim)
            task = AgentTask.objects.get(pk=claim.task_id)
            self.assertEqual(task.attempts, expected_attempt)
            self.assertEqual(task.state, "queued" if expected_attempt < 3 else "failed")
            if expected_attempt < 3:
                AgentTask.objects.filter(pk=task.pk).update(due_at=timezone.now())

    def test_task_month_rollover(self):
        self.enable()
        svc.schedule_due()
        task = AgentTask.objects.get()
        AgentTask.objects.filter(pk=task.pk).update(month=(self.month-timedelta(days=1)).replace(day=1))
        self.assertIsNone(svc.claim_next())
        task.refresh_from_db()
        self.assertEqual(task.state, "cancelled")
        self.assertEqual(svc.schedule_due(), 1)

    def test_officer_api_self_scope_and_reject_foreign_ids(self):
        from rest_framework.test import APIRequestFactory, force_authenticate
        from .api import SupervisorStatusAPI

        factory = APIRequestFactory()
        view = SupervisorStatusAPI.as_view()

        def call(method, ctx, body=None):
            request = (factory.post("/api/mobile/v1/fundraising/supervisor/", body, format="json")
                       if method == "post" else factory.get("/api/mobile/v1/fundraising/supervisor/"))
            request.session = {"cg_membership_version": ctx.ngo.membership_access_version}
            force_authenticate(request, user=ctx.user)
            return view(request)

        denied = call("post", self.ctx, {"enabled": True, "ngo_id": str(self.foreign.ngo.pk)})
        self.assertEqual(denied.status_code, 400)
        self.assertFalse(AgentTenantConfig.objects.exists())
        response = call("post", self.ctx, {"enabled": True, "scan_interval": 300})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["enabled"])
        self.assertFalse(call("get", self.foreign).data["enabled"])
        self.assertEqual(AgentTenantConfig.objects.count(), 1)
        self.assertFalse(call("post", self.ctx, {"enabled": False}).data["enabled"])
