"""Remote, review-only draft generation; no beneficiary or financial data is sent."""

import json
import os
import re

import httpx

from .contracts import draft_generation_prompt, draft_generation_schema, validate_draft

DEFAULT_MODEL = "gemini-3.1-flash-lite"
ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models"
RESPONSE_LIMIT = 1_000_000


class GeminiUnavailable(Exception):
    """Safe configuration or remote-service failure (no secrets or raw response)."""


def _fetch(model, key, payload):
    """One bounded HTTPS request; no implicit redirects or billable retries."""
    try:
        with httpx.Client(
            timeout=httpx.Timeout(45.0, connect=10.0),
            follow_redirects=False,
            trust_env=False,
        ) as client:
            with client.stream(
                "POST",
                f"{ENDPOINT}/{model}:generateContent",
                headers={"x-goog-api-key": key, "Accept": "application/json"},
                json=payload,
            ) as response:
                if response.status_code != 200:
                    # Do not expose upstream body, URL, credentials or headers.
                    raise GeminiUnavailable("Remote generation unavailable.")
                raw = bytearray()
                for chunk in response.iter_bytes():
                    if len(raw) + len(chunk) > RESPONSE_LIMIT:
                        raise ValueError("AI response exceeded allowed size.")
                    raw.extend(chunk)
    except httpx.RequestError:
        raise GeminiUnavailable("Remote generation unavailable.") from None
    return json.loads(raw)


def generate_gemini():
    key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("CAREGRID_FUNDRAISING_MODEL", DEFAULT_MODEL).strip()
    if not key or any(ch.isspace() for ch in key):
        raise GeminiUnavailable("Gemini API key is not configured.")
    if len(model) > 120 or not re.fullmatch(r"gemini-[a-z0-9][a-z0-9.-]*", model):
        raise GeminiUnavailable("Gemini model is not configured correctly.")

    # The endpoint accepts only a fixed purpose. Never include the financial
    # record, beneficiary identity, raw messages, credentials or other data.
    schema = draft_generation_schema()
    payload = {
        "contents": [{"role": "user", "parts": [{"text": draft_generation_prompt(schema)}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseJsonSchema": schema,
            "candidateCount": 1,
            "maxOutputTokens": 4096,
            "temperature": 0.2,
        },
    }

    result = _fetch(model, key, payload)
    # Blocked, truncated or ambiguous responses must never become drafts.
    candidates = result.get("candidates")
    if not isinstance(candidates, list) or len(candidates) != 1:
        raise ValueError("Missing or ambiguous model response.")
    candidate = candidates[0]
    if candidate.get("finishReason") != "STOP":
        raise ValueError("Incomplete or blocked model response.")
    parts = candidate.get("content", {}).get("parts", [])
    if not isinstance(parts, list) or not parts:
        raise ValueError("Missing model content.")
    text = []
    for part in parts:
        if not isinstance(part, dict):
            raise ValueError("Invalid model content.")
        if part.get("thought") is True:
            continue
        if not isinstance(part.get("text"), str) or not set(part).issubset(
            {"text", "thought", "thoughtSignature"}
        ):
            raise ValueError("Unexpected model content.")
        text.append(part["text"])
    # Reject duplicate JSON properties instead of accepting the last instance.
    def unique_object(pairs):
        obj = {}
        for name, value in pairs:
            if name in obj:
                raise ValueError("Duplicate JSON property.")
            obj[name] = value
        return obj

    draft = json.loads("".join(text), object_pairs_hook=unique_object)
    if not isinstance(draft, dict) or set(draft) != {"strategy", "content"}:
        raise ValueError("Unexpected draft fields.")
    return validate_draft({**draft, "provider": "gemini", "model": model})
