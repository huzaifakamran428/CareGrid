"""Offline provider and endpoint tests; never contact Google or require credentials."""
import json
import os
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from ai_services.fundraising_service.app.main import app
from ai_services.fundraising_service.contracts import mock_draft
from ai_services.fundraising_service import gemini

TOKEN = "test-internal-token-" + "x" * 32
KEY = "test-only-not-a-real-gemini-key"
MODEL = "gemini-3.1-flash-lite"


def good_draft():
    draft = mock_draft()
    return {name: draft[name] for name in ("strategy", "content")}


def envelope(draft=None, finish="STOP"):
    return {"candidates": [{"finishReason": finish, "content": {
        "parts": [{"text": json.dumps(good_draft() if draft is None else draft, ensure_ascii=False)}]
    }}]}


class GeminiProviderTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "CAREGRID_FUNDRAISING_TOKEN": TOKEN,
            "CAREGRID_FUNDRAISING_PROVIDER": "gemini",
            "CAREGRID_FUNDRAISING_MODEL": MODEL,
            "GEMINI_API_KEY": KEY,
        }, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def post(self, headers=None, body=None):
        return self.client.post(
            "/draft", headers={"X-Service-Token": TOKEN} if headers is None else headers,
            json={"purpose": "monthly_welfare_subsidy"} if body is None else body,
        )

    def remote(self, handler):
        real = httpx.Client(transport=httpx.MockTransport(handler))
        return patch.object(gemini.httpx, "Client", return_value=real)

    def test_success_headers_schema_and_minimal_data(self):
        def handler(req):
            self.assertEqual(str(req.url), f"{gemini.ENDPOINT}/{MODEL}:generateContent")
            self.assertEqual(req.headers["x-goog-api-key"], KEY)
            self.assertNotIn(KEY, str(req.url))
            self.assertNotIn(KEY.encode(), req.content)
            self.assertNotIn(TOKEN.encode(), req.content)
            payload = json.loads(req.content)
            self.assertEqual(payload["generationConfig"]["responseMimeType"], "application/json")
            self.assertEqual(payload["generationConfig"]["candidateCount"], 1)
            self.assertEqual(set(payload), {"contents", "generationConfig"})
            self.assertNotIn("verified_requirement", req.content.decode())
            return httpx.Response(200, json=envelope())

        with self.remote(handler):
            response = self.post()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["provider"], "gemini")
        self.assertEqual(response.json()["model"], MODEL)
        self.assertEqual(response.json()["content"], good_draft()["content"])

    def test_mock_still_default_when_provider_unset(self):
        os.environ.pop("CAREGRID_FUNDRAISING_PROVIDER")
        with patch.object(gemini, "_fetch") as fetch:
            response = self.post()
        self.assertEqual(response.json()["provider"], "mock")
        fetch.assert_not_called()

    def test_ollama_dispatch_preserved(self):
        os.environ["CAREGRID_FUNDRAISING_PROVIDER"] = "ollama"
        draft = {**good_draft(), "provider": "ollama", "model": "qwen3:4b"}
        with patch("ai_services.fundraising_service.app.main.generate_ollama", return_value=draft) as call:
            response = self.post()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["provider"], "ollama")
        call.assert_called_once_with()

    def test_bad_internal_token_does_not_call_api(self):
        with patch.object(gemini, "_fetch") as fetch:
            response = self.post(headers={"X-Service-Token": "wrong"})
        self.assertEqual(response.status_code, 401)
        fetch.assert_not_called()

    def test_rejects_extra_personal_data(self):
        with patch.object(gemini, "_fetch") as fetch:
            response = self.post(body={"purpose": "monthly_welfare_subsidy", "patient": "private"})
        self.assertEqual(response.status_code, 422)
        fetch.assert_not_called()

    def test_missing_api_key_fails_closed(self):
        os.environ.pop("GEMINI_API_KEY")
        with patch.object(gemini, "_fetch") as fetch:
            response = self.post()
        self.assertEqual(response.status_code, 503)
        fetch.assert_not_called()

    def test_invalid_model_cannot_change_endpoint(self):
        os.environ["CAREGRID_FUNDRAISING_MODEL"] = "gemini-../../example"
        with patch.object(gemini, "_fetch") as fetch:
            self.assertEqual(self.post().status_code, 503)
        fetch.assert_not_called()

    def test_rate_limit_and_upstream_errors_are_sanitized(self):
        for status in (401, 403, 429, 500, 302):
            with self.subTest(status=status), self.remote(
                lambda req: httpx.Response(status, text=KEY, headers={"Location": "https://invalid.example/"})
            ):
                response = self.post()
                self.assertEqual(response.status_code, 503)
                self.assertNotIn(KEY, response.text)

    def test_remote_timeout(self):
        def handler(req):
            raise httpx.ReadTimeout("test-only-secret", request=req)
        with self.remote(handler):
            response = self.post()
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("test-only-secret", response.text)

    def test_invalid_generated_claims_and_shape_rejected(self):
        broken = good_draft()
        broken["content"]["caption_en"] = "Donate 100 at https://invalid.example"
        extra = {**good_draft(), "provider": "mock"}
        missing = good_draft()
        del missing["content"]["script_ur"]
        for draft in (broken, extra, missing, []):
            with self.subTest(draft=draft), patch.object(gemini, "_fetch", return_value=envelope(draft)):
                self.assertEqual(self.post().status_code, 502)

    def test_truncation_block_and_no_candidates(self):
        for result in (envelope(finish="MAX_TOKENS"), envelope(finish="SAFETY"), {"candidates": []}, {}):
            with self.subTest(result=result), patch.object(gemini, "_fetch", return_value=result):
                self.assertEqual(self.post().status_code, 502)

    def test_duplicate_json_property_rejected(self):
        result = envelope()
        result["candidates"][0]["content"]["parts"][0]["text"] = json.dumps(good_draft()).replace(
            '"strategy":', '"strategy":"collective_giving","strategy":', 1)
        with patch.object(gemini, "_fetch", return_value=result):
            self.assertEqual(self.post().status_code, 502)

    def test_thought_parts_are_not_returned(self):
        result = envelope()
        result["candidates"][0]["content"]["parts"].insert(0, {"thought": True, "text": "hidden"})
        with patch.object(gemini, "_fetch", return_value=result):
            response = self.post()
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("hidden", response.text)

    def test_oversized_and_invalid_response(self):
        for data in (b"x" * (gemini.RESPONSE_LIMIT + 1), b"not-json"):
            with self.subTest(size=len(data)), self.remote(lambda req: httpx.Response(200, content=data)):
                self.assertEqual(self.post().status_code, 502)


if __name__ == "__main__":
    unittest.main()
