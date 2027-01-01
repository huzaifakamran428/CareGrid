"""Offline, deterministic provider contract tests. No live credentials or requests."""
import os
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from . import meta_oauth as oauth
from . import social_connector as meta


class MetaOAuthTests(unittest.TestCase):
    def setUp(self):
        env = {"CAREGRID_SOCIAL_CONNECT_LIVE": "1", "CAREGRID_META_APP_ID": "1234",
               "CAREGRID_META_APP_SECRET": "synthetic-app-secret", "CAREGRID_META_GRAPH_VERSION": "v27.0",
               "CAREGRID_META_REDIRECT_URI": "https://example.org" + oauth.CALLBACK,
               "CAREGRID_SOCIAL_LIVE": "1", "CAREGRID_SOCIAL_ENGAGEMENT_LIVE": "1"}
        self.p = patch.dict(os.environ, env)
        self.p.start()
        self.addCleanup(self.p.stop)

    def test_authorization_fixed_origin_and_no_secret(self):
        url = urlsplit(oauth.authorization_url("fake-state"))
        self.assertEqual(url.hostname, "www.facebook.com")
        self.assertEqual(url.scheme, "https")
        self.assertEqual(parse_qs(url.query)["state"], ["fake-state"])
        self.assertNotIn("synthetic-app-secret", url.query)
        with patch.dict(os.environ, {"CAREGRID_META_REDIRECT_URI": "http://evil.example" + oauth.CALLBACK}):
            with self.assertRaises(meta.SocialConfigError):
                oauth.authorization_url("fake-state")

    def test_disabled_no_graph_calls(self):
        with patch.dict(os.environ, {"CAREGRID_SOCIAL_CONNECT_LIVE": "0"}):
            with patch("httpx.Client") as client:
                with self.assertRaises(meta.SocialConfigError):
                    oauth.inspect_page("synthetic-page-token")
                client.assert_not_called()

    def test_page_identity_and_permissions(self):
        debug = {"data": {"app_id": "1234", "type": "PAGE", "is_valid": True,
                           "scopes": list(oauth.REQUIRED | {"pages_messaging"}),
                           "granular_scopes": [{"scope": "pages_messaging", "target_ids": ["77"]}]}}
        with patch.object(oauth, "graph", side_effect=[debug, {"id": "99", "name": "NGO"}]):
            result = oauth.inspect_page("synthetic-page-token", "99")
            self.assertEqual(result["page_id"], "99")
            self.assertNotIn("pages_messaging", result["scopes"])
        with patch.object(oauth, "graph", side_effect=[debug, {"id": "99", "name": "NGO"}]):
            with self.assertRaises(meta.SocialConfigError):
                oauth.inspect_page("synthetic-page-token", "100")
        for invalid in ({"type": "USER"}, {"app_id": "777"}, {"is_valid": False}, {"scopes": []}):
            with patch.object(oauth, "graph", return_value={"data": {**debug["data"], **invalid}}):
                with self.assertRaises(meta.SocialConfigError):
                    oauth.inspect_page("synthetic-page-token")

    def test_missing_permission_is_named_and_never_inferred(self):
        debug = {"data": {"app_id": "1234", "type": "PAGE", "is_valid": True,
            "scopes": ["pages_read_engagement"], "granular_scopes": [
                {"scope": "pages_manage_posts", "target_ids": ["88"]}]}}
        with patch.object(oauth, "graph", return_value=debug) as graph:
            with self.assertRaisesRegex(meta.SocialConfigError, "pages_manage_posts"):
                oauth.resolve_manual_token("synthetic-page-token")
            graph.assert_called_once()

    def test_debug_fallback_app_token(self):
        debug = {"data": {"app_id": "1234", "type": "PAGE", "is_valid": True,
            "scopes": list(oauth.REQUIRED)}}
        with patch.object(oauth, "graph", side_effect=[meta.SocialRemoteError("denied"),
                {"access_token": "synthetic-app-token"}, debug, {"id": "88", "name": "NGO"}]) as graph:
            self.assertEqual(oauth.inspect_page("synthetic-page-token")["page_id"], "88")
            self.assertEqual(graph.call_args_list[2].kwargs["token"], "synthetic-app-token")

    def test_user_token_resolves_exact_page_only(self):
        user = {"data": {"app_id": "1234", "type": "USER", "is_valid": True,
            "scopes": list(oauth.REQUIRED | {"pages_show_list"})}}
        page = {"data": {"app_id": "1234", "type": "PAGE", "is_valid": True, "scopes": list(oauth.REQUIRED)}}
        row = {"id": "88", "name": "NGO", "access_token": "synthetic-page-token", "tasks": ["CREATE_CONTENT"]}
        with patch.object(oauth, "graph", side_effect=[user, user, {"data": [row]}, page, {"id": "88", "name": "NGO"}]):
            info, token = oauth.resolve_manual_token("synthetic-user-token")
            self.assertEqual((info["page_id"], token), ("88", "synthetic-page-token"))
        with patch.object(oauth, "graph", side_effect=[user, user, {"data": [row, {**row, "id": "89"}]}]):
            info, pages = oauth.resolve_manual_token("synthetic-user-token")
            self.assertIsNone(info)
            self.assertEqual([p["page_id"] for p in pages], ["88", "89"])

    def test_incomplete_page_listing_cannot_auto_select(self):
        user = {"data": {"app_id": "1234", "type": "USER", "is_valid": True,
            "scopes": list(oauth.REQUIRED | {"pages_show_list"})}}
        response = {"data": [{"id": "88", "name": "NGO", "access_token": "synthetic-page-token",
            "tasks": ["CREATE_CONTENT"]}], "paging": {"next": "https://example.org"}}
        with patch.object(oauth, "graph", side_effect=[user, user, response]):
            with self.assertRaisesRegex(meta.SocialConfigError, "incomplete"):
                oauth.resolve_manual_token("synthetic-user-token")

    def test_granular_rows_are_unioned_and_other_pages_are_blocked(self):
        debug = {"data": {"app_id": "1234", "type": "PAGE", "is_valid": True,
            "scopes": list(oauth.REQUIRED), "granular_scopes": [
                {"scope": "pages_manage_posts", "target_ids": ["77"]},
                {"scope": "pages_manage_posts", "target_ids": ["88"]}]}}
        with patch.object(oauth, "graph", side_effect=[debug, {"id":"88","name":"NGO"}]):
            self.assertEqual(oauth.inspect_page("synthetic-page-token")["page_id"], "88")
        with patch.object(oauth, "graph", side_effect=[debug, {"id":"99","name":"Other"}]):
            with self.assertRaisesRegex(meta.SocialConfigError, "does not cover"):
                oauth.inspect_page("synthetic-page-token")

    def test_page_discovery_ignores_unapproved_task(self):
        response = {"data": [
            {"id": "88", "name": "NGO", "access_token": "synthetic-page-token", "tasks": ["CREATE_CONTENT"]},
            {"id": "99", "name": "Other", "access_token": "synthetic-page-token", "tasks": ["ANALYZE"]},
        ], "paging": {"next": "https://evil.example", "cursors": {"after": "some-cursor"}}}
        with patch.object(oauth, "graph", side_effect=[
            {"access_token": "synthetic-user-token"}, {"access_token": "synthetic-long-lived-token"},
            response, {"data": []}]) as graph:
            result = oauth.discover_pages("code")
            self.assertEqual([x["page_id"] for x in result], ["88"])
            self.assertEqual(graph.call_args_list[-1].args[0], "me/accounts")

    def test_db_connector_scope_and_faq(self):
        connector = meta.Facebook("88", token="synthetic-page-token", scopes=["pages_manage_posts"])
        with patch.object(connector, "_request") as req:
            with self.assertRaises(meta.SocialConfigError):
                connector.reply_comment("88_99", "test")
            req.assert_not_called()
        self.assertEqual(meta.classify("What is CareGrid?"), ("about", "en"))
        self.assertEqual(meta.classify("محفوظ عطیہ کیسے دیں؟"), ("safety", "ur"))
        self.assertEqual(meta.classify("My account password is abc"), ("unknown", "en"))
        self.assertIn("Never share", meta.answer("safety", "en", ""))
        self.assertEqual(meta.answer("unknown", "en", ""), "")
