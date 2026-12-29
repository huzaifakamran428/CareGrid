"""Local, deterministic media renderer. Never renders arbitrary model text."""
from decimal import Decimal
from html import escape
from urllib.parse import urlsplit

PROVIDER = "local-svg-v1"
COPY = {
    "en": ("Support essential welfare", "Verified funding shortfall", "Help close the gap through responsible community giving.", "DRAFT — NOT APPROVED"),
    "ur": ("ضروری فلاحی خدمات کی مدد کریں", "تصدیق شدہ مالی کمی", "ذمہ دارانہ اجتماعی تعاون کے ذریعے مدد کریں۔", "مسودہ — منظور شدہ نہیں"),
}


def validate_destination(url):
    if url is None:
        return None
    if not isinstance(url, str) or not 1 <= len(url) <= 500:
        raise ValueError("Invalid configured destination.")
    if any(ord(c) < 33 or ord(c) > 126 for c in url) or "\\" in url:
        raise ValueError("Invalid configured destination.")
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or not parsed.hostname or "." not in parsed.hostname
            or parsed.username or parsed.password or parsed.fragment):
        raise ValueError("Only verified HTTPS donation destinations are allowed.")
    return url


def generate_assets(amount, currency, destination=None):
    if currency != "PKR" or not isinstance(amount, Decimal) or not amount.is_finite() or not 0 < amount <= Decimal("9999999999.99") or amount != amount.quantize(Decimal("0.01")):
        raise ValueError("Invalid verified shortfall.")
    destination = validate_destination(destination)
    label = f"PKR {amount:,.2f}"
    posters, captions = {}, {}
    for lang, (title, heading, caption, draft) in COPY.items():
        rtl = ' direction="rtl" unicode-bidi="embed"' if lang == "ur" else ""
        def line(y, value, size, fill, rtl_attr=rtl):
            return (f'<text x="540" y="{y}" font-family="Noto Sans Arabic, Arial, sans-serif" '
                    f'font-size="{size}" fill="{fill}" text-anchor="middle"{rtl_attr}>'
                    f'{escape(value)}</text>')
        posters[lang] = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1080" viewBox="0 0 1080 1080">'
            '<rect width="1080" height="1080" fill="#123D35"/>'
            '<rect x="55" y="55" width="970" height="970" rx="40" fill="#F5F8F4"/>'
            + line(150, "CareGrid", 52, "#123D35", "")
            + '<rect x="180" y="185" width="720" height="72" rx="24" fill="#E3EDE4"/>'
            + line(233, draft, 30, "#174639")
            + line(370, title, 40, "#123D35")
            + line(487, heading, 31, "#365D54")
            + '<rect x="125" y="530" width="830" height="150" rx="38" fill="#176B56"/>'
            + line(625, label, 64, "#FFFFFF", "")
            + line(786, "Together for welfare" if lang == "en" else "مل کر فلاحی خدمات کی مدد کریں", 34, "#123D35")
            + line(910, "Human review required" if lang == "en" else "انسانی جائزہ ضروری ہے", 27, "#365D54")
            + "</svg>"
        )
        captions[lang] = f"{draft}. {heading}: {label}. {caption}"
        if destination:
            captions[lang] += f" {destination}"
    return {
        "renderer": PROVIDER,
        "mime_type": "image/svg+xml",
        "shortfall": str(amount.quantize(Decimal("0.01"))),
        "currency": currency,
        "posters": posters,
        "captions": captions,
        "donation_destination": destination,
        "review_required": True,
        "publication_authorized": False,
    }
