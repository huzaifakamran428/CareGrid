"""Integration tests use synthetic PostgreSQL fixtures and mocked Meta calls."""
from datetime import timedelta
from unittest.mock import patch
from cryptography.fernet import Fernet
from django.test import TestCase, override_settings, tag
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from mobile_api import test_fundraising_social as fixture
from services.finance_service.apps.live_workflows import social_accounts as accounts, social
from services.finance_service.apps.live_workflows.models import SocialAccount, SocialOAuthFlow, VideoSocialPublication
from ai_services.fundraising_service import social_connector as meta, meta_oauth


@override_settings(CAREGRID_INTEGRATED_ADMIN=True, CAREGRID_SHARED_CORE=False)
@tag("postgresql")
class SocialAccountTests(TestCase):
    make_ngo = fixture.SocialIntegrationTests.make_ngo
    need = fixture.SocialIntegrationTests.need
    context_for = fixture.SocialIntegrationTests.context_for
    scan = fixture.SocialIntegrationTests.scan
    seed = fixture.SocialIntegrationTests.seed
    review = fixture.SocialIntegrationTests.review
    enable_live = fixture.SocialIntegrationTests.enable_live

    def setUp(self):
        fixture.SocialIntegrationTests.setUp(self)
        patch.dict("os.environ", {"CAREGRID_SOCIAL_TOKEN_KEY": Fernet.generate_key().decode(),
            "CAREGRID_SOCIAL_CONNECT_LIVE": "1", "CAREGRID_META_APP_ID": "1234",
            "CAREGRID_META_APP_SECRET": "synthetic-app-secret", "CAREGRID_META_GRAPH_VERSION": "v27.0",
            "CAREGRID_META_REDIRECT_URI": "https://example.org" + meta_oauth.CALLBACK,
            "CAREGRID_SOCIAL_PAGES_JSON": "{}"}).start()
        self.info = {"page_id": "123456", "name": "Test Page", "scopes": list(meta_oauth.REQUIRED),
                     "expires_at": timezone.now()+timedelta(days=1)}
        self.token = "synthetic-page-token"

    def connect(self, ctx=None):
        with patch.object(meta_oauth, "inspect_page", return_value=self.info):
            return accounts.manual(ctx or self.ctx, self.token)

    def test_manual_user_token_page_chooser_is_private_and_single_use(self):
        pages = [{"page_id": "123456", "name": "Test Page", "token": self.token},
                 {"page_id": "999", "name": "Other Page", "token": "synthetic-other-token"}]
        with patch.object(meta_oauth, "resolve_manual_token", return_value=(None, pages)):
            result = accounts.manual(self.ctx, "synthetic-user-token")
        self.assertEqual(result["status"], "choose")
        self.assertNotIn("token", result["pages"][0])
        flow = SocialOAuthFlow.objects.get(pk=result["flow_id"])
        self.assertNotIn(self.token, flow.candidates_ciphertext)
        with self.assertRaises(ValidationError):
            accounts.confirm(self.foreign, result["flow_id"], "123456")
        with patch.object(meta_oauth, "inspect_page", return_value=self.info):
            accounts.confirm(self.ctx, result["flow_id"], "123456")
            with self.assertRaises(ValidationError):
                accounts.confirm(self.ctx, result["flow_id"], "123456")
        row = SocialAccount.objects.get(ngo=self.ctx.ngo)
        self.assertEqual(accounts.decrypt(row.token_ciphertext), self.token)
        flow.refresh_from_db()
        self.assertEqual(flow.candidates_ciphertext, "")

    def test_encrypted_tenant_reserved_and_disconnected(self):
        data = self.connect()
        row = SocialAccount.objects.get()
        self.assertNotIn(self.token, row.token_ciphertext)
        self.assertNotIn("token", data)
        self.assertEqual(accounts.decrypt(row.token_ciphertext), self.token)
        with self.assertRaises(ValidationError):
            self.connect(self.foreign)
        accounts.disconnect(self.ctx)
        row.refresh_from_db()
        self.assertFalse(row.active)
        self.assertEqual(row.token_ciphertext, "")
        self.assertEqual(accounts.page_mapping(), {})

    def test_oauth_state_single_use_and_owner(self):
        from urllib.parse import urlsplit, parse_qs
        flow = accounts.start(self.ctx)
        state = parse_qs(urlsplit(flow["authorization_url"]).query)["state"][0]
        candidates = [{"page_id": "123456", "name": "Test Page", "token": self.token}]
        with patch.object(meta_oauth, "discover_pages", return_value=candidates) as discover:
            with self.assertRaises(ValidationError):
                accounts.callback(self.foreign, state, "code")
            accounts.callback(self.ctx, state, "code")
            with self.assertRaises(ValidationError):
                accounts.callback(self.ctx, state, "code")
            discover.assert_called_once()
        with self.assertRaises(ValidationError):
            accounts.confirm(self.foreign, flow["flow_id"], "123456")
        with patch.object(meta_oauth, "inspect_page", return_value=self.info):
            accounts.confirm(self.ctx, flow["flow_id"], "123456")
        self.assertEqual(SocialOAuthFlow.objects.get().status, "completed")
        self.assertEqual(SocialOAuthFlow.objects.get().candidates_ciphertext, "")

    def test_same_token_verification_does_not_invalidate_approval(self):
        self.enable_live()
        self.connect()
        pub = self.review(mode="live")
        self.connect()
        pub.refresh_from_db()
        self.assertEqual(pub.status, "queued")
        self.assertEqual(SocialAccount.objects.get(ngo=self.ctx.ngo).revision, 1)

    def test_unselected_tenant_live_jobs_are_not_claimed(self):
        self.enable_live()
        self.connect()
        pub = self.review(mode="live")
        with patch.dict("os.environ", {"CAREGRID_LIVE_NGO_ID": str(self.foreign.ngo.pk)}):
            with patch.object(meta.Facebook, "upload") as upload:
                social.worker_tick(self.ctx.user.pk, self.ctx.ngo.pk)
                upload.assert_not_called()
        pub.refresh_from_db()
        self.assertEqual(pub.status, "queued")

    def test_disconnect_blocks_live_approval_before_upload(self):
        self.enable_live()
        self.connect()
        pub = self.review(mode="live")
        self.assertEqual(pub.package["connection_revision"], 1)
        accounts.disconnect(self.ctx)
        pub.refresh_from_db()
        self.assertEqual(pub.status, "blocked")
        with patch.object(meta.Facebook, "upload") as upload:
            self.assertEqual(social.dispatch_publication(self.ctx.user.pk, self.ctx.ngo.pk, pub.pk), "blocked")
            upload.assert_not_called()

    def test_paused_supervisor_does_not_claim(self):
        pub = self.review()
        social.worker_tick(self.ctx.user.pk, self.ctx.ngo.pk, require_enabled=True)
        pub.refresh_from_db()
        self.assertEqual(pub.status, "queued")

    def test_crashed_write_never_replayed(self):
        self.enable_live()
        self.connect()
        pub = self.review(mode="live")
        VideoSocialPublication.objects.filter(pk=pub.pk).update(status="sending", updated_at=timezone.now()-timedelta(minutes=20))
        with patch.object(meta.Facebook, "upload") as upload:
            social.worker_tick(self.ctx.user.pk, self.ctx.ngo.pk)
            upload.assert_not_called()
        pub.refresh_from_db()
        self.assertEqual(pub.status, "uncertain")
