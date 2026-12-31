"""Google Gemini video Interactions API. No remote URL follows, raw logs or paid retries."""
import base64
import binascii
import json
import os
import re
import time
import httpx
from .creative_plan import VIDEO_MODEL, VIDEO_SECONDS

ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/interactions"
MAX_VIDEO = 40 * 1024 * 1024
MAX_RESPONSE = MAX_VIDEO * 4 // 3 + 2 * 1024 * 1024
ID = re.compile(r"[A-Za-z0-9_-]{1,220}\Z")
PENDING = {"in_progress", "pending", "queued"}


class CreativeDeferred(Exception):
    """Safe pending/configuration/quota state, with no second billable submission."""
    def __init__(self, code):
        self.code = code
        super().__init__(code)


class VideoProviderError(Exception):
    def __init__(self, code, *, terminal=False):
        self.code = code
        self.terminal = terminal
        super().__init__(code)


def config():
    mode = os.getenv("CAREGRID_VIDEO_PROVIDER", "local").strip().lower()
    if mode == "local":
        return mode, "local-ffmpeg-espeak-v1"
    if mode != "gemini":
        raise CreativeDeferred("video_configuration_required")
    return mode, VIDEO_MODEL


def require_live():
    key = os.getenv("GEMINI_API_KEY", "").strip()
    try:
        daily_limit = int(os.getenv("CAREGRID_VIDEO_DAILY_LIMIT", "0"))
        if not 1 <= daily_limit <= 20:
            raise ValueError
    except ValueError:
        raise CreativeDeferred("video_configuration_required") from None
    if (os.getenv("CAREGRID_VIDEO_PROVIDER", "local").strip().lower() != "gemini"
            or os.getenv("CAREGRID_VIDEO_LIVE") != "1"
            or not key or any(ch.isspace() for ch in key)):
        raise CreativeDeferred("video_configuration_required")
    return key, daily_limit


def valid_id(value):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise VideoProviderError("invalid_interaction_id")
    return value


def _request(method, key, *, operation_id=None, payload=None):
    url = ENDPOINT + ("/" + valid_id(operation_id) if operation_id is not None else "")
    started = time.monotonic()
    try:
        with httpx.Client(timeout=httpx.Timeout(300.0, connect=10.0), follow_redirects=False, trust_env=False) as client:
            with client.stream(method, url, headers={"x-goog-api-key": key, "Accept": "application/json"},
                               json=payload) as response:
                if response.status_code != 200:
                    # Only definite 4xx rejections can be treated as terminal. Unknown POST outcomes never replay.
                    raise VideoProviderError("provider_http_" + str(response.status_code),
                                             terminal=response.status_code in (400, 401, 403, 404, 429))
                data = bytearray()
                for chunk in response.iter_bytes():
                    if len(data) + len(chunk) > MAX_RESPONSE or time.monotonic() - started > 360:
                        raise VideoProviderError("provider_response_limit")
                    data.extend(chunk)
    except httpx.RequestError:
        raise VideoProviderError("provider_connection_uncertain") from None
    try:
        result = json.loads(data)
    except (ValueError, UnicodeError):
        raise VideoProviderError("provider_invalid_json") from None
    if not isinstance(result, dict):
        raise VideoProviderError("provider_invalid_response")
    return result


def submit(key, prompt):
    # Official Gemini Omni video request. Background mode is optional because support
    # can vary by Google model/account; the documented synchronous route is the default.
    payload = {"model": VIDEO_MODEL, "input": prompt, "response_format": {
        "type": "video", "aspect_ratio": "9:16", "resolution": "720p", "duration": str(VIDEO_SECONDS) + "s"}}
    if os.getenv("CAREGRID_VIDEO_BACKGROUND", "0") == "1":
        payload["background"] = True
        payload["store"] = True
    else:
        # Retaining the interaction ID permits recovery by GET after local processing fails.
        payload["store"] = True
    result = _request("POST", key, payload=payload)
    valid_id(result.get("id"))
    return result


def poll(key, operation_id):
    result = _request("GET", key, operation_id=operation_id)
    if result.get("id") != operation_id:
        raise VideoProviderError("provider_interaction_mismatch")
    return result


def extract_video(result):
    """Exactly one inline MP4 in the model output; never fetch a provider-supplied URL."""
    status = result.get("status")
    if status in PENDING:
        raise CreativeDeferred("video_generation_pending")
    if status != "completed":
        raise VideoProviderError("provider_generation_failed", terminal=True)
    if result.get("model") not in (None, VIDEO_MODEL):
        raise VideoProviderError("provider_model_mismatch", terminal=True)
    clips = []
    for step in result.get("steps", []):
        if isinstance(step, dict) and step.get("type") == "model_output":
            for part in step.get("content", []):
                if isinstance(part, dict) and part.get("type") == "video":
                    clips.append(part)
    if len(clips) != 1 or clips[0].get("mime_type") != "video/mp4":
        raise VideoProviderError("provider_video_missing", terminal=True)
    encoded = clips[0].get("data")
    if not isinstance(encoded, str) or not 1 <= len(encoded) <= MAX_VIDEO * 4 // 3 + 8:
        raise VideoProviderError("provider_video_missing", terminal=True)
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        raise VideoProviderError("provider_video_invalid", terminal=True) from None
    if not 12 <= len(raw) <= MAX_VIDEO or raw[4:8] != b"ftyp":
        raise VideoProviderError("provider_video_invalid", terminal=True)
    return raw
