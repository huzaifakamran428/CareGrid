"""Trusted local planning policy: only aggregate categories cross the provider boundary."""
from decimal import Decimal
from .video import digest

VERSION = "caregrid-creative-v1"
VIDEO_MODEL = "gemini-omni-1.2-flash"
VIDEO_SECONDS = 15
FOCI = ("general", "lab", "medicine", "combined")
SHOTS = {
    "general": (
        "Macro shot of anonymous adult hands arranging clean blank welfare supplies on a walnut counter.",
        "Slow lateral slider shot of orderly unbranded supplies and a welcoming empty community service desk.",
        "Gentle upward crane shot of a warm, sunlit, empty community reception entrance.",
    ),
    "lab": (
        "Macro shot of sealed unlabelled specimen tubes and a clean laboratory bench, no samples visible.",
        "Smooth lateral tracking shot across a tidy empty diagnostic lab, microscope and generic equipment.",
        "Gentle upward dolly shot of a bright, welcoming empty laboratory reception desk.",
    ),
    "medicine": (
        "Macro shot of generic unlabelled medicine cartons neatly arranged on a clean pharmacy counter.",
        "Slow lateral tracking shot of an orderly pharmacy shelf and anonymous adult hands arranging blank cartons.",
        "Gentle upward dolly shot of an inviting, unbranded pharmacy consultation counter.",
    ),
    "combined": (
        "Macro shot of a clean microscope beside generic sealed unlabelled medical supplies.",
        "Smooth match cut between a tidy diagnostic laboratory and generic pharmacy shelves, both empty.",
        "Gentle upward crane shot towards a welcoming empty community welfare reception.",
    ),
}
TITLES = {
    "general": ("Support essential welfare", "ضروری فلاحی خدمات کی مدد کریں"),
    "lab": ("Support access to lab tests", "لیبارٹری ٹیسٹ تک رسائی میں مدد کریں"),
    "medicine": ("Support access to medicine", "ادویات تک رسائی میں مدد کریں"),
    "combined": ("Support essential healthcare", "ضروری صحت کی سہولیات کی مدد کریں"),
}
OPENING = {
    "general": ("Essential welfare services matter.", "ضروری فلاحی خدمات اہم ہیں۔"),
    "lab": ("Access to laboratory tests matters.", "لیبارٹری ٹیسٹ تک رسائی اہم ہے۔"),
    "medicine": ("Access to essential medicine matters.", "ضروری ادویات تک رسائی اہم ہے۔"),
    "combined": ("Access to essential health services matters.", "ضروری صحت کی سہولیات تک رسائی اہم ہے۔"),
}
MIDDLE = {
    "urgent": ("Help address the verified funding gap.", "تصدیق شدہ مالی کمی پوری کرنے میں مدد کریں۔"),
    "focused": ("Your support can help meet verified needs.", "آپ کا تعاون تصدیق شدہ ضروریات میں مدد کر سکتا ہے۔"),
    "community": ("Together we can support verified welfare needs.", "مل کر تصدیق شدہ فلاحی ضروریات میں مدد کریں۔"),
}
CTA = ("Contact the NGO for verified donation details.", "عطیات کی تصدیق شدہ تفصیلات کے لیے ادارے سے رابطہ کریں۔")


def choose_focus(metrics, eligible_unfunded):
    """No medical claim is derived from unverified, completed or stale quotes."""
    if Decimal(str(eligible_unfunded)) <= 0:
        return "general"
    labs = int(metrics.get("lab_unfunded_quotes", 0) or 0) > 0
    meds = int(metrics.get("medicine_unfunded_quotes", 0) or 0) > 0
    return "combined" if labs and meds else "lab" if labs else "medicine" if meds else "general"


def build_prompt(focus, urgency):
    if focus not in FOCI or urgency not in MIDDLE:
        raise ValueError("Unsupported creative policy.")
    pacing = {"urgent": "purposeful but calm, never alarming",
              "focused": "steady, clear and reassuring",
              "community": "warm, measured and hopeful"}[urgency]
    first, middle, last = SHOTS[focus]
    return (
        "Generate a single cinematic 15-second portrait 9:16 social fundraising B-roll reel. "
        "This is an illustrative fictional scene, never documentary evidence. "
        "High-end humanitarian editorial cinematography: soft natural window light, realistic materials, "
        "rich but restrained emerald and cream grading, stable camera, gentle depth of field, "
        "clean composition with generous empty space at top and bottom for editorial overlays. "
        f"Editing rhythm: {pacing}. Maintain a coherent visual palette and lighting. "
        f"0–5 seconds: {first} 5–10 seconds: {middle} 10–15 seconds: {last} "
        "Make clean purposeful cuts at the boundaries, never rapid flashes. "
        "No identifying faces, children, patients, distress, medical outcomes, receipts, interfaces, "
        "documents, readable text, QR codes, brand logos, currency, or real organization names. "
        "No speech, music, sound effects, or narration; silent visual footage only. "
        "The application will add exact verified financial text and bilingual narration separately. "
        "Keep the footage dignified, authentic-looking, and clearly illustrative."
    )


def make_plan(*, verified, shortfall, snapshot, source, provider, model):
    verified, shortfall = Decimal(str(verified)), Decimal(str(shortfall))
    if not (verified.is_finite() and shortfall.is_finite() and Decimal(0) < shortfall <= verified):
        raise ValueError("A positive verified shortfall is required.")
    # Only a same-source financial snapshot can specialize the creative focus.
    focus = choose_focus(snapshot.get("metrics", {}), snapshot.get("eligible_unfunded", 0)) if snapshot else "general"
    fraction = shortfall / verified
    priority = int(snapshot.get("priority", 0)) if snapshot else 0
    urgency = "urgent" if fraction >= Decimal(".5") or priority >= 70 else "focused" if fraction >= Decimal(".2") else "community"
    texts = {}
    for index, lang in enumerate(("en", "ur")):
        texts[lang] = {
            "headline": TITLES[focus][index],
            "narration": [OPENING[focus][index], MIDDLE[urgency][index], CTA[index]],
        }
    return {
        "version": VERSION, "source_digest": source, "focus": focus, "urgency": urgency,
        "target_audience": "general community donors", "aspect_ratio": "9:16",
        "clip_seconds": VIDEO_SECONDS, "resolution": "720p", "provider": provider,
        "model": model, "narrative": ["need", "verified action", "responsible call to action"],
        "shot_plan": list(SHOTS[focus]), "languages": texts,
        "prompt": build_prompt(focus, urgency), "publication_authorized": False,
        "review_required": True, "financial_values_remote": False,
    }


def validate_plan(plan, source, expected_digest, provider, model):
    if (not isinstance(plan, dict) or plan.get("version") != VERSION
            or plan.get("source_digest") != source or digest(plan) != expected_digest
            or plan.get("provider") != provider or plan.get("model") != model
            or plan.get("review_required") is not True or plan.get("publication_authorized") is not False):
        raise ValueError("Creative plan failed integrity validation.")
    focus, urgency = plan["focus"], plan["urgency"]
    if (plan["prompt"] != build_prompt(focus, urgency) or plan["shot_plan"] != list(SHOTS[focus])
            or plan["clip_seconds"] != VIDEO_SECONDS or plan["aspect_ratio"] != "9:16"
            or plan["resolution"] != "720p"):
        raise ValueError("Creative prompt differs from trusted policy.")
    for i, lang in enumerate(("en", "ur")):
        if plan["languages"][lang] != {"headline": TITLES[focus][i],
                "narration": [OPENING[focus][i], MIDDLE[urgency][i], CTA[i]]}:
            raise ValueError("Narration differs from trusted policy.")
    return plan
