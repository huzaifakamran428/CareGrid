"""Synthetic PostgreSQL Phase 3/4 verification; all remote calls mocked."""
import json
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
from django.test import TestCase, override_settings, tag
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from mobile_api import test_fundraising_agent as fixture
from services.finance_service.apps.live_workflows import social
from services.finance_service.apps.live_workflows.models import FundraisingAgentRun, VideoSocialPublication, SocialViewerExchange
from ai_services.fundraising_service.video import digest
from ai_services.fundraising_service import social_connector as meta


@override_settings(CAREGRID_INTEGRATED_ADMIN=True, CAREGRID_SHARED_CORE=False)
@tag("postgresql")
class SocialIntegrationTests(TestCase):
    make_ngo = fixture.AgentIntegrationTests.make_ngo
    need = fixture.AgentIntegrationTests.need
    context_for = fixture.AgentIntegrationTests.context_for
    scan = fixture.AgentIntegrationTests.scan
    seed = fixture.AgentIntegrationTests.seed

    def setUp(self):
        fixture.AgentIntegrationTests.setUp(self)
        patch("services.finance_service.apps.live_workflows.social.officer_context", side_effect=self.context_for).start()
        patch.dict("os.environ", {"CAREGRID_SOCIAL_LIVE":"0","CAREGRID_SOCIAL_ENGAGEMENT_LIVE":"0",
            "CAREGRID_VERIFIED_DONATION_URLS":json.dumps({str(self.ctx.ngo.pk):"https://example.org/donate"})}).start()
        self.seed()
        result = self.scan()
        self.assertEqual(result["stage"], "awaiting_review", result)
        self.run_id = result["run_id"]
        self.when = timezone.now().isoformat()

    def review(self, mode="sandbox", decision="approved", **kwargs):
        val = social.preview(self.ctx, self.run_id, "en", mode, self.when)
        inputs = dict(run_id=self.run_id, language="en", mode=mode, scheduled_for=self.when,
                      expected_digest=val["package_digest"], decision=decision, confirmed=True,
                      reason="Needs revision" if decision=="rejected" else "")
        inputs.update(kwargs)
        return social.decide(self.ctx, **inputs)

    def publish(self, row):
        return social.dispatch_publication(self.ctx.user.pk, self.ctx.ngo.pk, row.pk)

    def simulate(self, row, event, viewer, message, channel="comment"):
        return social.simulate(self.ctx, row.pk, channel, event, viewer, message)

    def reply(self, pk):
        return social.dispatch_exchange(self.ctx.user.pk, self.ctx.ngo.pk, pk)

    def enable_live(self):
        patch.dict("os.environ", {"CAREGRID_SOCIAL_LIVE":"1", "CAREGRID_SOCIAL_ENGAGEMENT_LIVE":"1",
            "CAREGRID_SOCIAL_PAGES_JSON":json.dumps({str(self.ctx.ngo.pk):"123456"}),
            "CAREGRID_META_GRAPH_VERSION":"v27.0","CAREGRID_META_PAGE_TOKEN_123456":"synthetic-only",
            "CAREGRID_META_APP_SECRET":"test-secret-only-not-real"}).start()
        run = FundraisingAgentRun.objects.get(pk=self.run_id)
        obj = dict(run.manifest)
        obj.pop("manifest_digest")
        obj["presentation"] = "publication_candidate_v1"
        obj["manifest_digest"] = digest(obj)
        FundraisingAgentRun.objects.filter(pk=run.pk).update(manifest=obj)

    def test_recommended_preview_requires_human_and_worker_processes_due_job(self):
        with patch.dict("os.environ", {"CAREGRID_AUTOMATION_MODE": "sandbox", "CAREGRID_AUTOMATION_LANGUAGE": "ur"}):
            pack = social.recommended_preview(self.ctx, self.run_id)
            self.assertEqual(pack["language"], "en")  # fixture only has English
            self.assertFalse(pack["publication_authorized"])
            self.assertFalse(VideoSocialPublication.objects.exists())
            inputs = dict(run_id=self.run_id, language=pack["language"], mode=pack["mode"],
                scheduled_for=pack["scheduled_for"], expected_digest=pack["package_digest"],
                decision="approved", confirmed=False, reason="")
            with self.assertRaises(ValidationError):
                social.decide(self.ctx, **inputs)
            row = social.decide(self.ctx, **{**inputs, "confirmed": True})
            with self.assertRaises(ValidationError):
                social.recommended_preview(self.ctx, self.run_id)
            with patch.object(meta.Facebook, "upload") as upload, patch("django.utils.timezone.now",
                    return_value=row.scheduled_for+timedelta(seconds=1)):
                social.worker_tick(self.ctx.user.pk, self.ctx.ngo.pk)
                row.refresh_from_db()
                self.assertEqual(row.status, "simulated")
                upload.assert_not_called()

    def test_recommended_live_never_falls_back_to_sandbox(self):
        with patch.dict("os.environ", {"CAREGRID_AUTOMATION_MODE": "live", "CAREGRID_SOCIAL_LIVE": "0"}):
            with self.assertRaises(ValidationError):
                social.recommended_preview(self.ctx, self.run_id)
        self.assertFalse(VideoSocialPublication.objects.exists())

    def test_exact_approval_required_and_idempotent(self):
        with self.assertRaises(ValidationError):
            self.review(expected_digest="0"*64)
        with self.assertRaises(ValidationError):
            self.review(confirmed=False)
        self.assertFalse(VideoSocialPublication.objects.exists())
        row = self.review()
        self.assertEqual(self.review().pk,row.pk)
        with patch.object(meta.Facebook,"upload") as upload:
            self.assertEqual(self.publish(row),"simulated")
            self.assertEqual(self.publish(row),"simulated")
            upload.assert_not_called()
        self.assertEqual(VideoSocialPublication.objects.count(),1)

    def test_rejection_cannot_publish(self):
        row = self.review(decision="rejected")
        self.assertEqual(self.publish(row),"rejected")
        with self.assertRaises(ValidationError):
            self.review()

    def test_cancel_and_foreign_scope(self):
        row = self.review()
        with self.assertRaises(NotFound):
            social.cancel(self.foreign,row.pk)
        self.assertEqual(social.list_publications(self.foreign),[])
        social.cancel(self.ctx,row.pk)
        self.assertEqual(self.publish(row),"cancelled")

    def test_tampered_file_blocks_publication(self):
        row = self.review()
        run = FundraisingAgentRun.objects.get(pk=self.run_id)
        (Path(self.temp.name)/run.manifest["directory"]/"en.mp4").write_bytes(b"tampered")
        self.assertEqual(self.publish(row),"blocked")

    def test_stale_gap_blocks_publication(self):
        row = self.review()
        self.need(amount="40000.00")
        self.assertEqual(self.publish(row),"blocked")

    def test_sandbox_assistance_dedupe_opt_out_and_unknown(self):
        row=self.review()
        self.publish(row)
        event=self.simulate(row,"event1","viewer1","How can I donate?")
        self.assertIn("https://example.org/donate",event["reply"])
        self.assertEqual(event["status"],"queued")
        self.assertEqual(self.simulate(row,"event1","viewer1","How can I donate?")["id"],event["id"])
        self.assertEqual(self.reply(event["id"]),"simulated")
        self.assertEqual(self.simulate(row,"event2","viewer1","donate")["status"],"blocked")
        self.assertEqual(self.simulate(row,"event3","viewer2","stop")["status"],"opted_out")
        self.assertEqual(self.simulate(row,"event4","viewer2","donate")["status"],"blocked")
        self.assertEqual(self.simulate(row,"event5","viewer3","Send bank credentials")["status"],"escalated")
        ur=self.simulate(row,"event6","viewer4","عطیہ کیسے دیں؟","messenger")
        self.assertEqual(ur["language"],"ur")
        self.assertIn("https://example.org/donate",ur["reply"])
        self.assertFalse(SocialViewerExchange.objects.exclude(target_id="").exists())

    def test_live_requires_flags_and_new_candidate(self):
        with self.assertRaises(ValidationError):
            self.review(mode="live")
        self.enable_live()
        self.assertEqual(self.review(mode="live").mode,"live")

    def test_live_confirmed_receipt_no_replay_and_messenger(self):
        self.enable_live()
        row=self.review(mode="live")
        with patch.object(meta.Facebook,"upload",return_value="789") as upload:
            self.assertEqual(self.publish(row),"submitted")
            self.assertEqual(self.publish(row),"submitted")
            upload.assert_called_once()
        with patch.object(meta.Facebook,"confirmed",return_value=True):
            self.assertEqual(social.refresh_publication(self.ctx.user.pk,self.ctx.ngo.pk,row.pk),"published")
        payload={"object":"page","entry":[{"id":"123456","messaging":[{"sender":{"id":"900"},"recipient":{"id":"123456"},
            "timestamp":int(timezone.now().timestamp()*1000),"message":{"mid":"m_1","text":"donate"}}]}]}
        self.assertEqual(social.ingest_messenger(payload),1)
        self.assertEqual(social.ingest_messenger(payload),1)
        ex=SocialViewerExchange.objects.get()
        with patch.object(meta.Facebook,"reply_messenger",return_value="reply_1") as send:
            self.assertEqual(self.reply(ex.pk),"sent")
            self.assertEqual(self.reply(ex.pk),"sent")
            send.assert_called_once()
        ex.refresh_from_db()
        self.assertEqual(ex.target_id,"")

    def test_live_ambiguous_write_never_replayed(self):
        self.enable_live()
        row=self.review(mode="live")
        with patch.object(meta.Facebook,"upload",side_effect=meta.SocialRemoteError("test")) as upload:
            self.assertEqual(self.publish(row),"uncertain")
            self.assertEqual(self.publish(row),"uncertain")
            upload.assert_called_once()

    def test_local_messenger_poll_only_latest_unanswered_and_deduplicates(self):
        self.enable_live()
        row=self.review(mode="live")
        with patch.object(meta.Facebook,"upload",return_value="789"):
            self.assertEqual(self.publish(row),"submitted")
        with patch.object(meta.Facebook,"confirmed",return_value=True):
            self.assertEqual(social.refresh_publication(self.ctx.user.pk,self.ctx.ngo.pk,row.pk),"published")
        now=timezone.now()+timedelta(seconds=2)
        def msg(mid,sender,text,dt):
            return {"id":mid,"from":{"id":sender},"message":text,"created_time":dt.isoformat()}
        threads=[{"id":"thread_1","messages":{"data":[msg("m_live_1","900","How can I donate?",now)]}},
                 {"id":"thread_2","messages":{"data":[msg("m_live_2","901","donate",now),msg("m_answered","123456","staff answer",now+timedelta(seconds=1))]}}]
        with patch.dict("os.environ",{"CAREGRID_SOCIAL_MESSENGER_POLL":"1"}), \
                patch("services.finance_service.apps.live_workflows.social.cache.add",return_value=True), \
                patch.object(meta.Facebook,"pending_messenger_threads",return_value=threads):
            self.assertEqual(social.poll_messenger(self.ctx.user.pk,self.ctx.ngo.pk),1)
            self.assertEqual(social.poll_messenger(self.ctx.user.pk,self.ctx.ngo.pk),1)
        event=SocialViewerExchange.objects.get()
        self.assertEqual(event.intent,"donate")
        self.assertEqual(event.channel,"messenger")
        self.assertEqual(social.exchange_status(event)["mode"],"live")
        with patch.object(meta.Facebook,"reply_messenger",return_value="m_reply") as send:
            self.assertEqual(self.reply(event.pk),"sent")
            self.assertEqual(self.reply(event.pk),"sent")
            send.assert_called_once()

    def test_renewed_same_page_can_observe_but_changed_facts_cannot_reply(self):
        from django.db import transaction
        self.enable_live()
        row=self.review(mode="live")
        with patch.object(meta.Facebook,"upload",return_value="789"):
            self.assertEqual(self.publish(row),"submitted")
        with patch.object(meta.Facebook,"confirmed",return_value=True):
            self.assertEqual(social.refresh_publication(self.ctx.user.pk,self.ctx.ngo.pk,row.pk),"published")
        row.refresh_from_db()
        current={**row.package,"connection_id":99,"connection_revision":2}
        with transaction.atomic(), patch.object(social,"package",return_value=current):
            self.assertEqual(social.live_reply_package(self.ctx,self.ctx.ngo,row),current)
        changed={**current,"caption":"changed"}
        with transaction.atomic(), patch.object(social,"package",return_value=changed):
            with self.assertRaises(ValidationError):
                social.live_reply_package(self.ctx,self.ctx.ngo,row)
            event=social.ingest(self.ctx,row.pk,"comment","789_1","900","789_1","donate",timezone.now()+timedelta(seconds=1))
            self.assertEqual(event.status,"escalated")
            self.assertEqual(event.reply,"")
