"""Final-suite synthetic PostgreSQL checks, no billable Gemini calls."""
import base64
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.test import TestCase, override_settings, tag
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from mobile_api import test_fundraising_a1 as fixture
from mobile_api.test_fundraising_agent import fake_render
from mobile_api.welfare import authorize_budget
from ai_services.fundraising_service import omni
from ai_services.fundraising_service.contracts import mock_draft
from ai_services.fundraising_service.video import sha256
from services.finance_service.apps.live_workflows import agent, creative_execution
from services.finance_service.apps.live_workflows.models import (
    CampaignCreativePlan, CampaignVideoJob, CampaignVideoQuota, CampaignApproval, VideoSocialPublication,
    FundraisingAgentRun,
)


@override_settings(CAREGRID_PORTAL_POSTGRES=True, CAREGRID_INTEGRATED_ADMIN=True,
                   CAREGRID_SHARED_CORE=False, CAREGRID_PRIVATE_PILOT=False)
@tag("postgresql")
class CreativeIntegrationTests(TestCase):
    make_ngo = fixture.FundraisingFoundationTests.make_ngo
    need = fixture.FundraisingFoundationTests.need

    def setUp(self):
        fixture.FundraisingFoundationTests.setUp(self)
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(patch.stopall)
        patch.dict("os.environ", {"CAREGRID_VIDEO_PROVIDER":"gemini", "CAREGRID_VIDEO_LIVE":"1",
                                  "CAREGRID_VIDEO_DAILY_LIMIT":"1", "GEMINI_API_KEY":"synthetic-key"}).start()
        patch("services.finance_service.apps.live_workflows.agent.officer_context", side_effect=self.context_for).start()
        patch("services.finance_service.apps.live_workflows.agent.private_root", return_value=Path(self.temp.name)).start()
        patch("services.finance_service.apps.live_workflows.campaigns.request_draft", side_effect=mock_draft).start()
        patch("services.finance_service.apps.live_workflows.creative_execution.check_tools",
              return_value=("ffmpeg", "ffprobe", "espeak")).start()
        patch("ai_services.fundraising_service.professional_video.normalize_source", side_effect=self.normalize).start()
        patch("ai_services.fundraising_service.professional_video.render_bundle", side_effect=self.render).start()
        authorize_budget(self.ctx, self.month, Decimal("20000.00"))
        self.need()

    def context_for(self, actor, ngo):
        for ctx in (self.ctx, self.foreign):
            if str(actor) == str(ctx.user.pk) and str(ngo) == str(ctx.ngo.pk):
                return ctx
        raise PermissionDenied()

    def normalize(self, raw, path, ffmpeg, ffprobe):
        path.write_bytes(raw)
        return {"size":path.stat().st_size, "sha256":sha256(path)}

    def render(self, path, plan, amount, footage, tools=None):
        return fake_render(path, {}, amount)

    def scan(self):
        return agent.tick(self.ctx.user.pk, self.ctx.ngo.pk, self.month, retry=True)

    def test_pending_poll_resume_and_review_integrity(self):
        completed = {"id":"v1_fixture", "status":"completed","model":"gemini-omni-1.2-flash",
                     "steps":[{"type":"model_output","content":[{"type":"video","mime_type":"video/mp4",
                        "data":base64.b64encode(b"\x00\x00\x00\x18ftypisom").decode()}]}]}
        with patch.object(omni, "submit", return_value={"id":"v1_fixture","status":"in_progress"}) as submit:
            with patch.object(omni, "poll", return_value=completed) as poll:
                first = self.scan()
                self.assertEqual(first["stage"], "video_generation_pending", first)
                self.assertEqual(FundraisingAgentRun.objects.get(pk=first["run_id"]).attempts, 0)
                final = self.scan()
                self.assertEqual(final["stage"], "awaiting_review", final)
                submit.assert_called_once()
                poll.assert_called_once()
        self.assertEqual(CampaignCreativePlan.objects.count(), 1)
        self.assertEqual(CampaignVideoJob.objects.get().status, "ready")
        self.assertEqual(CampaignVideoQuota.objects.get().reserved, 1)
        self.assertFalse(CampaignApproval.objects.exists())
        self.assertFalse(VideoSocialPublication.objects.exists())
        with self.assertRaises(NotFound):
            creative_execution.creative_status(self.foreign, first["run_id"])
        stream, _ = agent.review_file(self.ctx, first["run_id"], "en", "mp4")
        stream.close()
        CampaignCreativePlan.objects.update(plan_digest="0"*64)
        with self.assertRaises(ValidationError):
            agent.review_file(self.ctx, first["run_id"], "en", "mp4")

    def test_uncertain_submission_never_retries_post(self):
        with patch.object(omni, "submit", side_effect=omni.VideoProviderError("provider_connection_uncertain")) as submit:
            self.assertEqual(self.scan()["stage"], "video_operator_required")
            self.assertEqual(self.scan()["stage"], "video_operator_required")
            submit.assert_called_once()
        self.assertEqual(CampaignVideoJob.objects.get().status, "uncertain")
        self.assertEqual(CampaignVideoQuota.objects.get().reserved, 1)

    def test_cloud_disabled_no_quota_or_post(self):
        with patch.dict("os.environ", {"CAREGRID_VIDEO_LIVE":"0"}):
            with patch.object(omni, "submit") as submit:
                self.assertEqual(self.scan()["stage"], "video_configuration_required")
                submit.assert_not_called()
        self.assertFalse(CampaignVideoQuota.objects.exists())
        self.assertFalse(CampaignVideoJob.objects.exists())
