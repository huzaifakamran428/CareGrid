"""PostgreSQL integration checks using synthetic NGO records and stubbed media encoding."""
from decimal import Decimal
from pathlib import Path
import tempfile
from unittest.mock import patch

from django.test import TestCase, override_settings, tag
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from mobile_api import test_fundraising_a1 as fixture
from mobile_api.welfare import authorize_budget
from ai_services.fundraising_service.contracts import mock_draft
from ai_services.fundraising_service.video import sha256
from services.finance_service.apps.live_workflows import agent
from services.finance_service.apps.live_workflows.models import (
    CampaignApproval, FundraisingAgentRun, FundraisingCampaign, CampaignAsset, PublicationJob,
)


def fake_render(path, content, amount):
    path.mkdir()
    file = path / "en.mp4"
    file.write_bytes(b"synthetic review fixture only")
    return {"renderer": "test-fixture", "languages": {"en": {"files": {"en.mp4":
            {"sha256": sha256(file), "size": file.stat().st_size}}}}, "publication_authorized": False}


@override_settings(CAREGRID_INTEGRATED_ADMIN=True, CAREGRID_SHARED_CORE=False)
@tag("postgresql")
class AgentIntegrationTests(TestCase):
    make_ngo = fixture.FundraisingFoundationTests.make_ngo
    need = fixture.FundraisingFoundationTests.need

    def setUp(self):
        fixture.FundraisingFoundationTests.setUp(self)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(patch.stopall)
        patch("services.finance_service.apps.live_workflows.agent.officer_context",
              side_effect=self.context_for).start()
        patch("services.finance_service.apps.live_workflows.agent.private_root",
              return_value=Path(self.temp.name)).start()
        patch("services.finance_service.apps.live_workflows.campaigns.request_draft",
              side_effect=mock_draft).start()
        patch("services.finance_service.apps.live_workflows.agent.render_bundle",
              side_effect=fake_render).start()

    def context_for(self, actor, ngo):
        for ctx in (self.ctx, self.foreign):
            if str(actor) == str(ctx.user.pk) and str(ngo) == str(ctx.ngo.pk):
                return ctx
        raise PermissionDenied()

    def scan(self, **kwargs):
        return agent.tick(self.ctx.user.pk, self.ctx.ngo.pk, self.month, **kwargs)

    def seed(self):
        authorize_budget(self.ctx, self.month, Decimal("20000.00"))
        return self.need()

    def test_no_inputs_no_draft(self):
        self.assertEqual(self.scan()["stage"], "missing_verified_inputs")
        self.assertFalse(FundraisingAgentRun.objects.exists())

    def test_zero_gap_no_draft(self):
        authorize_budget(self.ctx, self.month, Decimal("30000.00"))
        self.need()
        self.assertEqual(self.scan()["stage"], "no_current_positive_gap")

    def test_resume_and_no_publication(self):
        self.seed()
        result = self.scan()
        self.assertEqual(result["stage"], "awaiting_review", result)
        self.assertEqual(self.scan()["run_id"], result["run_id"])
        self.assertEqual(FundraisingCampaign.objects.count(), 1)
        self.assertEqual(CampaignAsset.objects.count(), 1)
        self.assertFalse(CampaignApproval.objects.exists())
        self.assertFalse(PublicationJob.objects.exists())
        with self.assertRaises(NotFound):
            agent.review_file(self.foreign, result["run_id"], "en", "mp4")
        f, filename = agent.review_file(self.ctx, result["run_id"], "en", "mp4")
        with f:
            self.assertEqual(filename, "en.mp4")
            self.assertEqual(f.read(), b"synthetic review fixture only")
        row = FundraisingAgentRun.objects.get(pk=result["run_id"])
        (Path(self.temp.name) / row.manifest["directory"] / "en.mp4").write_bytes(b"tampered")
        with self.assertRaises(NotFound):
            agent.review_file(self.ctx, result["run_id"], "en", "mp4")

    def test_retry_reuses_draft_and_assets(self):
        self.seed()
        with patch("services.finance_service.apps.live_workflows.agent.render_bundle", side_effect=RuntimeError):
            result = self.scan()
        self.assertEqual(result["stage"], "failed")
        self.assertEqual(self.scan()["stage"], "retry_requires_operator")
        self.assertEqual(self.scan(retry=True)["stage"], "awaiting_review")
        self.assertEqual(FundraisingCampaign.objects.count(), 1)
        self.assertEqual(CampaignAsset.objects.count(), 1)

    def test_stale_need_blocks_preview(self):
        self.seed()
        row = self.scan()
        self.assertEqual(row["stage"], "awaiting_review")
        self.need(amount="40000.00")
        with self.assertRaises(ValidationError):
            agent.review_file(self.ctx, row["run_id"], "en", "mp4")

    def test_foreign_actor_denied(self):
        self.seed()
        with self.assertRaises(PermissionDenied):
            agent.tick(self.foreign.user.pk, self.ctx.ngo.pk, self.month)
