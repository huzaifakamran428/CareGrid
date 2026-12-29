"""Internal fundraising campaign generation API."""

import os
import json
import secrets

from typing import Literal
from urllib.request import Request, build_opener, ProxyHandler

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict

from ..contracts import (
    CONTENT_FIELDS,
    STRATEGIES,
    mock_draft,
    validate_draft,
)

app = FastAPI(
    title="CareGrid Fundraising AI",
    version="0.1.0",
)


class DraftRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    purpose: Literal["monthly_welfare_subsidy"]


def authenticate(token):

    configured = os.getenv("CAREGRID_FUNDRAISING_TOKEN", "")

    if len(configured) < 32:
        raise HTTPException(
            status_code=503,
            detail="Internal service authentication unavailable.",
        )

    if not token or not secrets.compare_digest(
        token.encode(),
        configured.encode(),
    ):
        raise HTTPException(status_code=401, detail="Unauthorized.")


def generate_ollama():

    model = os.getenv("CAREGRID_FUNDRAISING_MODEL", "").strip()

    if not model or len(model) > 120 or "cloud" in model.lower():
        raise ValueError("A local Ollama model must be configured.")

    schema = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "strategy": {
                "type": "string",
                "enum": sorted(STRATEGIES),
            },
            "content": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    key: {
                        "type": "string",
                        "maxLength": limit,
                    }
                    for key, limit in CONTENT_FIELDS.items()
                },
                "required": list(CONTENT_FIELDS),
            },
        },
        "required": ["strategy", "content"],
    }

    prompt = (
        "Create an unapproved, bilingual English and Urdu fundraising "
        "campaign draft supporting a monthly welfare subsidy initiative. "
        "Return a headline, short video narration script, and social "
        "media caption in each language. Choose a respectful strategy. "
        "Use natural Urdu script. Do not invent beneficiaries, incidents, "
        "medical claims, outcomes, statistics, promises, payment details, "
        "numbers, personal information, organization names, URLs, "
        "or fundraising amounts. Do not claim the campaign is approved. "
        "Verified financial facts will be included by the finance service. "
        "Return only JSON conforming to this schema: "
        + json.dumps(schema)
    )

    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "format": schema,
        "options": {
            "temperature": 0.2,
            "num_predict": 1600,
        },
    }

    request = Request(
        "http://127.0.0.1:11434/api/generate",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    opener = build_opener(ProxyHandler({}))

    with opener.open(request, timeout=120) as response:

        raw = response.read(1000001)

    if len(raw) > 1000000:
        raise ValueError("AI response exceeded allowed size.")

    result = json.loads(raw)

    if result.get("done") is not True:
        raise ValueError("Incomplete model response.")

    content = json.loads(result["response"])

    return validate_draft({
        **content,
        "provider": "ollama",
        "model": model,
    })


@app.get("/health")
def health():

    return {
        "status": "ok",
        "service": "fundraising",
    }


@app.post("/draft")
def draft(
    body: DraftRequest,
    x_service_token: str | None = Header(default=None),
):

    authenticate(x_service_token)

    mode = os.getenv(
        "CAREGRID_FUNDRAISING_PROVIDER",
        "mock",
    )

    try:

        if mode == "mock":
            return mock_draft()

        if mode == "ollama":
            return generate_ollama()

        raise HTTPException(
            status_code=503,
            detail="Generation provider unavailable.",
        )

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Campaign generation failed validation or is unavailable.",
        )
