"""Authenticated internal fundraising generation client."""

import os
import json

from urllib.request import Request, build_opener, ProxyHandler

from rest_framework.exceptions import ValidationError

from ai_services.fundraising_service.contracts import validate_draft


def request_draft():

    token = os.getenv("CAREGRID_FUNDRAISING_TOKEN", "")

    if len(token) < 32:
        raise ValidationError(
            "Fundraising AI service is not configured."
        )

    request = Request(
        "http://127.0.0.1:8011/draft",
        data=json.dumps({
            "purpose": "monthly_welfare_subsidy",
        }).encode(),
        headers={
            "Content-Type": "application/json",
            "X-Service-Token": token,
        },
        method="POST",
    )

    try:

        opener = build_opener(ProxyHandler({}))

        with opener.open(request, timeout=150) as response:

            raw = response.read(100001)

        if len(raw) > 100000:
            raise ValueError("AI response too large.")

        return validate_draft(json.loads(raw))

    except Exception as exc:

        raise ValidationError(
            "Campaign generation unavailable or invalid. "
            "No campaign has been saved."
        ) from exc
