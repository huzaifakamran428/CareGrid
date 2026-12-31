"""Shared validation contract for unapproved campaign drafts."""

import re
import json

STRATEGIES = {
    "community_support",
    "welfare_awareness",
    "collective_giving",
}

CONTENT_FIELDS = {
    "headline_en": 160,
    "headline_ur": 160,
    "script_en": 1800,
    "script_ur": 1800,
    "caption_en": 500,
    "caption_ur": 500,
}


def validate_content(value):

    if not isinstance(value, dict):
        raise ValueError("Invalid content object.")

    if set(value) != set(CONTENT_FIELDS):
        raise ValueError("Missing or unexpected campaign fields.")

    result = {}

    for key, limit in CONTENT_FIELDS.items():

        raw = value[key]

        if not isinstance(raw, str):
            raise ValueError("Invalid campaign text.")

        text = raw.strip()

        if not text or len(text) > limit:
            raise ValueError("Invalid campaign content length.")

        if (
            any(ch.isdigit() for ch in text)
            or re.search(
                r"https?://|www[.]|@|<|>",
                text,
                re.IGNORECASE,
            )
        ):
            raise ValueError(
                "Generated text cannot invent numbers or contact details."
            )

        if key.endswith("_ur") and not re.search(
            r"[\u0600-\u06ff]",
            text,
        ):
            raise ValueError("Urdu content required.")

        if key.endswith("_en") and not re.search(
            r"[A-Za-z]",
            text,
        ):
            raise ValueError("English content required.")

        result[key] = text

    return result


def validate_draft(value):

    if not isinstance(value, dict):
        raise ValueError("Invalid draft.")

    if set(value) != {"strategy", "content", "provider", "model"}:
        raise ValueError("Unexpected draft fields.")

    strategy = value["strategy"]

    if strategy not in STRATEGIES:
        raise ValueError("Unknown campaign strategy.")

    if value["provider"] not in {"mock", "ollama", "gemini"}:
        raise ValueError("Unknown generation provider.")

    model = value["model"]

    if not isinstance(model, str) or not 1 <= len(model) <= 120:
        raise ValueError("Invalid generation model.")

    return {
        "strategy": strategy,
        "content": validate_content(value["content"]),
        "provider": value["provider"],
        "model": model,
    }


def mock_draft():

    return validate_draft({
        "strategy": "community_support",
        "provider": "mock",
        "model": "deterministic-bilingual-v1",
        "content": {
            "headline_en": "Together for accessible welfare",
            "headline_ur": "مل کر فلاحی خدمات کو قابل رسائی بنائیں",

            "script_en": (
                "Access to essential welfare services matters. "
                "Your community can help support verified welfare needs. "
                "Learn about the approved fundraising initiative "
                "through CareGrid."
            ),

            "script_ur": (
                "ضروری فلاحی خدمات تک رسائی اہم ہے۔ "
                "آپ کی کمیونٹی تصدیق شدہ فلاحی ضروریات "
                "کی تکمیل میں مدد کر سکتی ہے۔ "
                "کیئر گرڈ کے ذریعے امدادی مہم کے بارے میں جانیں۔"
            ),

            "caption_en": (
                "Support accessible welfare through responsible "
                "and transparent community giving."
            ),

            "caption_ur": (
                "ذمہ دارانہ اور شفاف اجتماعی تعاون کے ذریعے "
                "فلاحی خدمات تک رسائی میں مدد کریں۔"
            ),
        },
    })


def draft_generation_schema():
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
    return schema


def draft_generation_prompt(schema):
    prompt = (
        "Create an unapproved, bilingual English and Urdu fundraising "
        "campaign draft supporting a monthly welfare subsidy initiative. "
        "Return a headline, short video narration script, and social "
        "media caption in each language. Choose a respectful strategy. "
        "Write an authentic social-video narrative: a brief hook, a clear verified-needs appeal, "
        "and one responsible call to action to contact the NGO. Keep each narration about 25 to 40 words; "
        "use professional, concise, culturally natural and non-exploitative language. "
        "Use natural Urdu script. Do not invent beneficiaries, incidents, "
        "medical claims, outcomes, statistics, promises, payment details, "
        "numbers, personal information, organization names, URLs, "
        "or fundraising amounts. Do not claim the campaign is approved. "
        "Verified financial facts will be included by the finance service. "
        "Return only JSON conforming to this schema: "
        + json.dumps(schema)
    )
    return prompt
