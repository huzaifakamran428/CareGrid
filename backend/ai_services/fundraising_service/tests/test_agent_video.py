"""Offline graph routing, CPU MP4/SRT production and policy checks."""
from decimal import Decimal
from pathlib import Path
import shutil
import struct
import tempfile
import unittest
import wave
from unittest.mock import patch

from ai_services.fundraising_service.agent_graph import route, run_graph
from ai_services.fundraising_service.contracts import mock_draft
from ai_services.fundraising_service.video import render_bundle, sha256, _split, _stamp, _frame, _display_text


def test_narrator(_, text, lang, path):
    # Synthetic non-silent test fixture, NOT actual speech.
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1); out.setsampwidth(2); out.setframerate(16000)
        out.writeframes(b"".join(struct.pack("<h", 600 if i % 20 < 10 else -600) for i in range(8000)))


class AgentVideoTests(unittest.TestCase):
    def test_routes(self):
        for stage, target in (("discovered", "draft"), ("drafted", "assets"), ("assets_ready", "video"),
                              ("awaiting_review", "end"), ("stale", "end")):
            self.assertEqual(route({"stage": stage}), target)

    def test_split_preserves_words(self):
        src = " ".join(["caregrid"] * 40)
        self.assertEqual(" ".join(_split(src)), src)

    def test_long_word_and_script_rejected(self):
        for src in ("x" * 106, "word " * 1000, ""):
            with self.assertRaises(ValueError):
                _split(src)

    def test_timing(self):
        self.assertEqual(_stamp(48), "00:00:02,000")
        self.assertEqual(_stamp(1441), "00:01:00,042")

    def test_rendered_frames(self):
        with tempfile.TemporaryDirectory() as base:
            for lang in ("en", "ur"):
                content = mock_draft()["content"]
                path = Path(base) / (lang + ".png")
                _frame(path, content["headline_" + lang], _split(content["script_" + lang])[0],
                       Decimal("1234.00"), lang, 0, 2)
                self.assertGreater(path.stat().st_size, 1000)

    def test_windows_basic_shaping_and_frames(self):
        # Force the Windows BASIC path even on a Linux RAQM-enabled build.
        try:
            import arabic_reshaper
            from bidi.algorithm import get_display
        except ImportError:
            self.skipTest("Urdu fallback packages are not installed")
        with patch("ai_services.fundraising_service.video.features.check", return_value=False):
            logical = "ضروری فلاحی خدمات کی مدد کریں۔"
            displayed, kwargs = _display_text(logical, "ur")
            self.assertEqual(kwargs, {})
            self.assertNotEqual(displayed, logical)
            self.assertTrue(any(0xFB50 <= ord(c) <= 0xFEFF for c in displayed))
            self.assertEqual(_display_text("CareGrid", "en"), ("CareGrid", {}))
            with tempfile.TemporaryDirectory() as base:
                for lang in ("en", "ur"):
                    content = mock_draft()["content"]
                    path = Path(base) / (lang + ".png")
                    _frame(path, content["headline_" + lang], _split(content["script_" + lang])[0],
                           Decimal("1234.00"), lang, 0, 2)
                    self.assertGreater(path.stat().st_size, 1000)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg not installed")
    def test_real_mp4_and_srt_both_languages(self):
        content = mock_draft()["content"].copy()
        content["script_en"] = "Help sustain essential welfare services through responsible community support. Together we can support verified welfare needs with care and transparency."
        content["script_ur"] = "ضروری فلاحی خدمات کی مدد کریں۔"
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "draft"
            result = render_bundle(dest, content, "1234.00",
                                   tools=(shutil.which("ffmpeg"), shutil.which("ffprobe"), None),
                                   narrate=test_narrator)
            self.assertFalse(result["publication_authorized"])
            for lang in ("en", "ur"):
                info = result["languages"][lang]
                self.assertGreater(info["duration"], 1)
                for filename, details in info["files"].items():
                    self.assertEqual(sha256(dest / filename), details["sha256"])
                captions = (dest / (lang + ".srt")).read_text(encoding="utf-8")
                for chunk in _split(content["script_" + lang]):
                    self.assertIn(chunk, captions)
                if lang == "en":
                    self.assertGreaterEqual(info["scenes"], 2)

    def test_invalid_draft_before_any_render(self):
        content = mock_draft()["content"].copy()
        content["script_en"] = "Give 999 dollars"
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "draft"
            with self.assertRaises(ValueError):
                render_bundle(dest, content, "1234.00", tools=("unused", "unused", None))
            self.assertFalse(dest.exists())

    def test_graph_transition_and_resume(self):
        try:
            import langgraph
        except ImportError:
            self.skipTest("LangGraph unavailable")
        calls = []
        class Tools:
            def draft(self):
                calls.append("draft"); return "drafted"
            def assets(self):
                calls.append("assets"); return "assets_ready"
            def video(self):
                calls.append("video"); return "awaiting_review"
        self.assertEqual(run_graph(Tools(), "discovered")["stage"], "awaiting_review")
        self.assertEqual(calls, ["draft", "assets", "video"])
        calls.clear()
        self.assertEqual(run_graph(Tools(), "assets_ready")["stage"], "awaiting_review")
        self.assertEqual(calls, ["video"])
        calls.clear()
        self.assertEqual(run_graph(Tools(), "awaiting_review")["stage"], "awaiting_review")
        self.assertEqual(calls, [])
