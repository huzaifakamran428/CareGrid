"""Fixed-host Meta Page OAuth and credential validation; no token logging."""
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
import re
from urllib.parse import urlencode, urlsplit
import httpx
from .social_connector import SocialConfigError, SocialRemoteError, numeric_id, app_secret

REQUIRED = {"pages_read_engagement", "pages_manage_posts"}
SCOPES = sorted(REQUIRED | {"pages_show_list", "pages_manage_engagement", "pages_messaging",
                            "pages_manage_metadata", "read_insights"})
CALLBACK = "/api/mobile/v1/fundraising/social/accounts/oauth/callback/"


def config(*, oauth=False):
    if os.getenv("CAREGRID_SOCIAL_CONNECT_LIVE") != "1":
        raise SocialConfigError("Live account connections are disabled by the server.")
    app_id = os.getenv("CAREGRID_META_APP_ID", "")
    version = os.getenv("CAREGRID_META_GRAPH_VERSION", "")
    secret = app_secret().decode()
    if not numeric_id(app_id) or not re.fullmatch(r"v[0-9]{1,2}\.[0-9]", version):
        raise SocialConfigError("Configure the Meta app ID and Graph API version.")
    callback = os.getenv("CAREGRID_META_REDIRECT_URI", "")
    if oauth:
        u = urlsplit(callback)
        if u.scheme != "https" or not u.hostname or u.username or u.password or u.query or u.fragment or u.path != CALLBACK:
            raise SocialConfigError("Configure the registered HTTPS CareGrid OAuth callback.")
    return app_id, secret, version, callback


def token_valid(token):
    return isinstance(token, str) and 10 <= len(token) <= 8192 and token.isascii() and not any(c.isspace() for c in token)


def graph(path, *, token="", params=None, method="GET", data=None):
    _, secret, version, _ = config()
    if not re.fullmatch(r"(?:oauth/access_token|debug_token|me|me/accounts|[0-9]{1,40}/subscribed_apps)", path):
        raise SocialConfigError("Invalid resource.")
    query = dict(params or {})
    headers = {}
    if token:
        if not token_valid(token):
            raise SocialConfigError("Invalid credential.")
        headers["Authorization"] = "Bearer " + token
        if path != "debug_token":
            query["appsecret_proof"] = hmac.new(secret.encode(), token.encode(), hashlib.sha256).hexdigest()
    try:
        with httpx.Client(timeout=httpx.Timeout(20, connect=8), follow_redirects=False, trust_env=False) as client:
            with client.stream(method, f"https://graph.facebook.com/{version}/{path}",
                               params=query, headers=headers, data=data) as response:
                if response.status_code != 200:
                    raise SocialRemoteError("Meta did not authorize the request.")
                raw = bytearray()
                for chunk in response.iter_bytes():
                    raw.extend(chunk)
                    if len(raw) > 1_000_000:
                        raise SocialRemoteError("Meta response exceeded the size limit.")
        result = json.loads(raw)
        if not isinstance(result, dict) or "error" in result:
            raise SocialRemoteError("Meta did not authorize the request.")
        return result
    except (httpx.HTTPError, OSError, ValueError, UnicodeError):
        raise SocialRemoteError("Meta did not authorize the request.") from None


def authorization_url(state):
    app_id, _, version, callback = config(oauth=True)
    return f"https://www.facebook.com/{version}/dialog/oauth?" + urlencode({
        "client_id": app_id, "redirect_uri": callback, "state": state,
        "response_type": "code", "scope": ",".join(SCOPES)})


def discover_pages(code):
    app_id, secret, _, callback = config(oauth=True)
    if not isinstance(code, str) or not 1 <= len(code) <= 4096:
        raise SocialConfigError("Invalid authorization code.")
    token = graph("oauth/access_token", params={"client_id": app_id, "client_secret": secret,
        "redirect_uri": callback, "code": code}).get("access_token")
    if not token_valid(token):
        raise SocialRemoteError("Authorization token unavailable.")
    token = graph("oauth/access_token", params={"grant_type": "fb_exchange_token", "client_id": app_id,
        "client_secret": secret, "fb_exchange_token": token}).get("access_token")
    if not token_valid(token):
        raise SocialRemoteError("Long-lived credential unavailable.")
    candidates = {}
    after = None
    # Use only fixed Graph paths, never follow a provider-supplied URL.
    for _ in range(5):
        params = {"fields": "id,name,access_token,tasks", "limit": 50}
        if after:
            params["after"] = after
        result = graph("me/accounts", token=token, params=params)
        rows = result.get("data")
        if not isinstance(rows, list):
            raise SocialRemoteError("Could not discover Pages.")
        for row in rows[:50]:
            if not isinstance(row, dict):
                continue
            pid, name, t, tasks = (row.get(k) for k in ("id", "name", "access_token", "tasks"))
            if (numeric_id(pid) and isinstance(name, str) and name.strip() and token_valid(t)
                    and isinstance(tasks, list) and any(task in tasks for task in ("CREATE_CONTENT", "MANAGE"))):
                candidates[pid] = {"page_id": pid, "name": name[:200], "token": t}
        paging = result.get("paging")
        cursors = paging.get("cursors", {}) if isinstance(paging, dict) else {}
        cursor = cursors.get("after") if isinstance(cursors, dict) else None
        if not isinstance(paging, dict) or not paging.get("next") or not isinstance(cursor, str) or not 1 <= len(cursor) <= 2048 or cursor == after:
            break
        after = cursor
    return list(candidates.values())


def inspect_page(token, expected=None):
    app_id, secret, _, _ = config()
    if not token_valid(token):
        raise SocialConfigError("Enter a valid Page access token.")
    debug = graph("debug_token", token=app_id + "|" + secret, params={"input_token": token}).get("data")
    if not isinstance(debug, dict) or debug.get("is_valid") is not True or str(debug.get("app_id")) != app_id or debug.get("type") != "PAGE":
        raise SocialConfigError("Use a valid Page token issued for the configured Meta app.")
    scopes = debug.get("scopes")
    if not isinstance(scopes, list) or not all(isinstance(s, str) for s in scopes) or not REQUIRED.issubset(scopes):
        raise SocialConfigError("Page token lacks publishing permissions.")
    info = graph("me", token=token, params={"fields": "id,name"})
    pid, name = info.get("id"), info.get("name")
    if not numeric_id(pid) or (expected and pid != expected) or not isinstance(name, str) or not name.strip():
        raise SocialConfigError("Token does not identify the selected Page.")
    granular = debug.get("granular_scopes", [])
    if isinstance(granular, list):
        for item in granular:
            if isinstance(item, dict) and item.get("scope") in SCOPES and isinstance(item.get("target_ids"), list) and pid not in item["target_ids"]:
                if item["scope"] in REQUIRED:
                    raise SocialConfigError("Publishing permission does not cover the selected Page.")
                scopes = [s for s in scopes if s != item["scope"]]
    deadlines = [debug.get(k) for k in ("expires_at", "data_access_expires_at")]
    expiry = min((x for x in deadlines if type(x) is int and x > 0), default=None)
    if expiry and (expiry <= datetime.now(timezone.utc).timestamp() or expiry >= 253402300799):
        raise SocialConfigError("Page credential expired.")
    return {"page_id": pid, "name": name.strip()[:200], "scopes": sorted(set(SCOPES) & set(scopes)),
            "expires_at": datetime.fromtimestamp(expiry, tz=timezone.utc) if expiry else None}


def subscribe(page, token):
    if not numeric_id(page):
        raise SocialConfigError("Invalid Page.")
    if graph(page + "/subscribed_apps", token=token, method="POST",
             data={"subscribed_fields": "messages"}).get("success") is not True:
        raise SocialRemoteError("Meta did not confirm the subscription.")
