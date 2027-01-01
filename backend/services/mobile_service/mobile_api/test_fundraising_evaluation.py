"""Synthetic PostgreSQL tests; no real payment or remote social calls."""
from uuid import uuid4
from unittest.mock import patch
from django.test import TestCase, override_settings, tag
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError, Throttled
from mobile_api import test_fundraising_social as fixture
from services.finance_service.apps.live_workflows import evaluation, social
from services.finance_service.apps.live_workflows.models import (SocialCampaignEvaluation,
    SocialDonationEvidence, VideoSocialPublication)
from ai_services.fundraising_service import social_connector as meta


@override_settings(CAREGRID_INTEGRATED_ADMIN=True, CAREGRID_SHARED_CORE=False)
@tag("postgresql")
class EvaluationIntegrationTests(TestCase):
    make_ngo = fixture.SocialIntegrationTests.make_ngo
    need = fixture.SocialIntegrationTests.need
    context_for = fixture.SocialIntegrationTests.context_for
    scan = fixture.SocialIntegrationTests.scan
    seed = fixture.SocialIntegrationTests.seed
    review = fixture.SocialIntegrationTests.review
    publish = fixture.SocialIntegrationTests.publish
    simulate = fixture.SocialIntegrationTests.simulate
    reply = fixture.SocialIntegrationTests.reply
    enable_live = fixture.SocialIntegrationTests.enable_live

    def setUp(self):
        fixture.SocialIntegrationTests.setUp(self)
        patch("services.finance_service.apps.live_workflows.evaluation.officer_context",
              side_effect=self.context_for).start()
        patch.dict("os.environ", {"CAREGRID_SOCIAL_INSIGHTS_LIVE":"0"}).start()

    def live_publication(self):
        self.enable_live()
        pub = self.review(mode="live")
        with patch.object(meta.Facebook, "upload", return_value="789"):
            self.assertEqual(self.publish(pub), "submitted")
        with patch.object(meta.Facebook, "confirmed", return_value=True):
            self.assertEqual(social.refresh_publication(self.ctx.user.pk, self.ctx.ngo.pk, pub.pk), "published")
        return pub

    def test_no_data_not_fabricated(self):
        report = evaluation.history(self.ctx, self.run_id, "live")["current"]
        self.assertEqual(report["inbound_events"], 0)
        self.assertIsNone(report["reply_percent_of_recorded_events"])
        self.assertIsNone(report["actual_total_donations"])
        self.assertIsNone(report["total_lifetime_video_plays"])

    def test_sandbox_isolated_and_immutable(self):
        pub = self.review()
        self.publish(pub)
        ex = self.simulate(pub, "event1", "viewer1", "donate")
        self.reply(ex["id"])
        key = uuid4()
        with patch.object(meta.Facebook, "lifetime_video_views") as remote:
            first = evaluation.snapshot(self.ctx, self.run_id, "sandbox", key, remote=True)
            self.simulate(pub, "event2", "viewer2", "unrecognized question")
            second = evaluation.snapshot(self.ctx, self.run_id, "sandbox", key, remote=True)
            remote.assert_not_called()
        self.assertEqual(first, second)
        self.assertEqual(first["observations"]["reply_count"], 1)
        self.assertEqual(first["observations"]["inbound_events"], 1)
        self.assertIsNone(first["observations"]["officer_attested_pkr"])
        self.assertEqual(evaluation.history(self.ctx, self.run_id, "live")["current"]["inbound_events"], 0)
        self.assertEqual(SocialCampaignEvaluation.objects.count(), 1)

    def test_tenant_scope_and_bad_mode(self):
        with self.assertRaises(NotFound):
            evaluation.history(self.foreign, self.run_id, "sandbox")
        with self.assertRaises(NotFound):
            evaluation.snapshot(self.foreign, self.run_id, "live", uuid4())
        with self.assertRaises(ValidationError):
            evaluation.snapshot(self.ctx, self.run_id, "wrong", uuid4())
        with self.assertRaises(ValidationError):
            evaluation.snapshot(self.ctx, self.run_id, "sandbox", "invalid")

    def test_only_live_settled_receipts_and_duplicates(self):
        pub = self.review()
        self.publish(pub)
        fields = {"reference":"FIN-2026-00001", "amount":"250.00",
                  "received_at":timezone.localdate().isoformat(), "confirmed_settled":True}
        with self.assertRaises(NotFound):
            evaluation.record_receipt(self.ctx, pub.pk, **fields)
        live = self.live_publication()
        with self.assertRaises(NotFound):
            evaluation.record_receipt(self.foreign, live.pk, **fields)
        with self.assertRaises(ValidationError):
            evaluation.record_receipt(self.ctx, live.pk, **{**fields, "confirmed_settled":False})
        first = evaluation.record_receipt(self.ctx, live.pk, **fields)
        self.assertEqual(first, evaluation.record_receipt(self.ctx, live.pk, **fields))
        with self.assertRaises(ValidationError):
            evaluation.record_receipt(self.ctx, live.pk, **{**fields, "amount":"251.00"})
        self.assertEqual(SocialDonationEvidence.objects.count(), 1)
        total = evaluation.history(self.ctx, self.run_id, "live")["current"]
        self.assertEqual(total["officer_attested_pkr"], "250.00")
        self.assertIsNone(total["actual_total_donations"])

    def test_deduplicated_daily_worker_and_read_only_insights(self):
        live = self.live_publication()
        with patch.dict("os.environ", {"CAREGRID_SOCIAL_INSIGHTS_LIVE":"1"}), \
                patch.object(meta.Facebook, "lifetime_video_views", return_value=42) as views, \
                patch.object(meta.Facebook, "upload") as upload:
            first = evaluation.worker_tick(self.ctx.user.pk, self.ctx.ngo.pk)
            second = evaluation.worker_tick(self.ctx.user.pk, self.ctx.ngo.pk)
            views.assert_called_once_with("789")
            upload.assert_not_called()
        self.assertEqual(len(first), 1)
        self.assertEqual(second, [])
        report = SocialCampaignEvaluation.objects.get().observations
        self.assertEqual(report["total_lifetime_video_plays"], 42)
        self.assertFalse(report["next_cycle"]["automatic_publication"])

    def test_unavailable_remote_insights_remain_unknown(self):
        self.live_publication()
        with patch.dict("os.environ", {"CAREGRID_SOCIAL_INSIGHTS_LIVE":"1"}), \
                patch.object(meta.Facebook, "lifetime_video_views", side_effect=meta.SocialRemoteError("test")):
            result = evaluation.snapshot(self.ctx, self.run_id, "live", uuid4(), remote=True)
        self.assertIsNone(result["observations"]["total_lifetime_video_plays"])
        self.assertEqual(result["observations"]["facebook_video_insights"][0]["state"], "unavailable")

    def test_live_worker_waits_for_confirmation_then_measures(self):
        self.enable_live()
        pub = self.review(mode="live")
        with patch.object(meta.Facebook, "lifetime_video_views",return_value=17) as views, \
                patch.dict("os.environ", {"CAREGRID_SOCIAL_INSIGHTS_LIVE":"1"}):
            self.assertEqual(evaluation.worker_tick(self.ctx.user.pk,self.ctx.ngo.pk), [])
            with patch.object(meta.Facebook,"upload",return_value="789"):
                self.assertEqual(self.publish(pub),"submitted")
            self.assertEqual(evaluation.worker_tick(self.ctx.user.pk,self.ctx.ngo.pk), [])
            with patch.object(meta.Facebook,"confirmed",return_value=True):
                self.assertEqual(social.refresh_publication(self.ctx.user.pk,self.ctx.ngo.pk,pub.pk),"published")
            self.assertEqual(len(evaluation.worker_tick(self.ctx.user.pk,self.ctx.ngo.pk)),1)
            self.assertEqual(evaluation.worker_tick(self.ctx.user.pk,self.ctx.ngo.pk), [])
            views.assert_called_once_with("789")
        self.assertEqual(SocialCampaignEvaluation.objects.get().observations["total_lifetime_video_plays"],17)

    def test_manual_live_refresh_collects_real_metric_with_cooldown(self):
        self.live_publication()
        with patch.dict("os.environ", {"CAREGRID_SOCIAL_INSIGHTS_LIVE":"1"}), \
                patch("services.finance_service.apps.live_workflows.evaluation.cache.add",side_effect=[True,False]), \
                patch.object(meta.Facebook,"lifetime_video_views",return_value=12) as remote:
            first=evaluation.refresh_snapshot(self.ctx,self.run_id,"live",uuid4())
            with self.assertRaises(Throttled):
                evaluation.refresh_snapshot(self.ctx,self.run_id,"live",uuid4())
            remote.assert_called_once_with("789")
        self.assertEqual(first["observations"]["total_lifetime_video_plays"],12)
        self.assertEqual(SocialCampaignEvaluation.objects.count(),1)
