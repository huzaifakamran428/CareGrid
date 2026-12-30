import os
import unittest
from unittest.mock import patch
from ai_services.fundraising_service import social_connector as meta


ENV = {"CAREGRID_SOCIAL_LIVE": "1", "CAREGRID_SOCIAL_INSIGHTS_LIVE": "1",
       "CAREGRID_SOCIAL_PAGES_JSON": '{"12345678-1234-4234-8234-123456789abc":"1234"}',
       "CAREGRID_META_GRAPH_VERSION": "v27.0", "CAREGRID_META_PAGE_TOKEN_1234": "synthetic-test-token"}


class VideoInsightsTests(unittest.TestCase):
    def test_read_only_lifetime_metric(self):
        with patch.dict(os.environ, ENV):
            client = meta.Facebook("1234")
            result = {"data":[{"name":"total_video_views","period":"lifetime","values":[{"value":42}]}]}
            with patch.object(client, "_request", return_value=result) as request:
                self.assertEqual(client.lifetime_video_views("5678"), 42)
                request.assert_called_once_with("GET", "5678/video_insights",
                    params={"metric":"total_video_views", "period":"lifetime"})

    def test_disabled_or_invalid_id_no_remote(self):
        with patch.dict(os.environ, ENV):
            client = meta.Facebook("1234")
            with patch.object(client, "_request") as request, patch.dict(os.environ, {"CAREGRID_SOCIAL_INSIGHTS_LIVE":"0"}):
                with self.assertRaises(meta.SocialConfigError):
                    client.lifetime_video_views("5678")
                request.assert_not_called()
            with patch.object(client, "_request") as request:
                with self.assertRaises(meta.SocialConfigError):
                    client.lifetime_video_views("https://wrong.example/")
                request.assert_not_called()

    def test_missing_invalid_values_not_zero(self):
        with patch.dict(os.environ, ENV):
            client = meta.Facebook("1234")
            for candidate in ({}, {"data":[]}, *[
                {"data":[{"name":"total_video_views","period":"lifetime","values":[{"value":v}]}]}
                for v in (-1, True, "42", None, 1.5)]):
                with patch.object(client, "_request", return_value=candidate):
                    with self.assertRaises(meta.SocialRemoteError):
                        client.lifetime_video_views("5678")

    def test_real_zero_stays_zero(self):
        with patch.dict(os.environ, ENV):
            client = meta.Facebook("1234")
            with patch.object(client, "_request", return_value={"data":[{"name":"total_video_views","period":"lifetime","values":[{"value":0}]}]}):
                self.assertEqual(client.lifetime_video_views("5678"), 0)
