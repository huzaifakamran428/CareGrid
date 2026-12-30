import unittest
from decimal import Decimal
from ai_services.fundraising_service.evaluation_metrics import summarize, compare


class EvaluationMetricsTests(unittest.TestCase):
    def test_empty_is_unknown_not_zero_success(self):
        report = summarize([], [], "live", [], 0, None)
        self.assertIsNone(report["total_lifetime_video_plays"])
        self.assertIsNone(report["reply_percent_of_recorded_events"])
        self.assertIsNone(report["actual_total_donations"])
        self.assertTrue(report["recommendations"])
        self.assertFalse(report["next_cycle"]["automatic_publication"])

    def test_sandbox_excludes_receipt_evidence(self):
        result = summarize([{"status":"simulated","count":1}],
            [{"status":"simulated","intent":"donate","count":2}], "sandbox", [], 1, Decimal("250.00"))
        self.assertEqual(result["reply_count"], 2)
        self.assertEqual(result["reply_percent_of_recorded_events"], 100)
        self.assertIsNone(result["officer_attested_pkr"])
        self.assertIsNone(result["actual_total_donations"])

    def test_live_confirmed_replies_and_unavailable_insights(self):
        result = summarize([{"status":"published","count":2}, {"status":"confirmed","count":2}],
            [{"status":"confirmed_reply","intent":"donate","count":1},
             {"status":"sent_without_receipt","intent":"donate","count":1},
             {"status":"escalated","intent":"unknown","count":2}], "live",
            [{"lifetime_views":42},{"lifetime_views":None}], 2, Decimal("999.50"))
        self.assertEqual(result["reply_count"], 1)
        self.assertEqual(result["reply_percent_of_recorded_events"], 25)
        self.assertEqual(result["officer_attested_pkr"], "999.50")
        self.assertEqual(result["confirmed_live_publications"], 2)
        self.assertIsNone(result["total_lifetime_video_plays"])
        self.assertTrue(any("reconcile" in x.lower() for x in result["recommendations"]))
        self.assertIsNone(result["actual_total_donations"])

    def test_snapshot_delta_no_cross_mode_or_unknown_assumptions(self):
        x = summarize([], [], "live", [], 0, None)
        y = summarize([{"status":"published","count":1},{"status":"confirmed","count":1}],
             [{"status":"confirmed_reply","intent":"thanks","count":3}], "live",
             [{"lifetime_views":0}], 0, None)
        self.assertEqual(compare(y, x)["reply_count_change"], 3)
        self.assertIsNone(compare(y, x)["total_lifetime_video_plays_change"])
        self.assertIsNone(compare(y, summarize([], [], "sandbox", [], 0, None)))
